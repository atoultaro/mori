from __future__ import annotations

import os
import io
import wave
from fastapi import FastAPI, HTTPException, Header, Response, UploadFile, File, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, generate_latest
from fastapi.responses import StreamingResponse, RedirectResponse
from dotenv import load_dotenv

from mori_ai.config import load_config
from mori_ai.context import TurnContext
from mori_ai.orchestrator import MoriOrchestrator
from mori_ai.providers.factory import llm_and_retriever, modular_asr_tts, voice_pipeline
from mori_ai.voice_router import VoiceRouter

app = FastAPI(title="Mori Companion API", version="0.1.0")

load_dotenv()
cfg = load_config()  # In production wire env/config overrides.
_llm, _retriever = llm_and_retriever()
orchestrator = MoriOrchestrator(cfg, llm=_llm, retriever=_retriever)
STREAMING_AUDIO = os.getenv("OPENAI_AUDIO_STREAMING", "false").lower() == "true"
_asr, _tts = modular_asr_tts(streaming=STREAMING_AUDIO)
_realtime = voice_pipeline("realtime_tool")
voice_router = VoiceRouter(orchestrator=orchestrator, asr=_asr, tts=_tts, realtime=_realtime)


class ChatRequest(BaseModel):
    message: str


class ChatResponse(BaseModel):
    reply: str


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def root():
    return RedirectResponse(url="/docs")


@app.get("/metrics")
def metrics():
    registry = CollectorRegistry()
    # In a larger app, register collectors centrally; here we use default registry.
    data = generate_latest()
    return Response(content=data, media_type=CONTENT_TYPE_LATEST)


@app.post("/chat", response_model=ChatResponse)
def chat(
    req: ChatRequest,
    x_session_id: str | None = Header(default=None, convert_underscores=False),
    x_variant: str | None = Header(default=None, convert_underscores=False),
    x_sample_content: str | None = Header(default=None, convert_underscores=False),
) -> ChatResponse:
    if not req.message:
        raise HTTPException(status_code=400, detail="message is required")
    variant = x_variant or "modular"
    sample_content = (x_sample_content or "").lower() == "true"
    ctx = TurnContext(
        variant=variant,
        session_id=x_session_id or "anon",
        sample_content=sample_content,
    )
    reply = orchestrator.respond(req.message, ctx=ctx)
    return ChatResponse(reply=reply)


@app.post("/voice")
def voice(
    file: UploadFile = File(...),
    x_session_id: str | None = Header(default=None, convert_underscores=False),
    x_variant: str | None = Header(default=None, convert_underscores=False),
    x_sample_content: str | None = Header(default=None, convert_underscores=False),
):
    variant = x_variant or "modular"
    sample_content = (x_sample_content or "").lower() == "true"
    ctx = TurnContext(
        variant=variant,
        session_id=x_session_id or "anon",
        sample_content=sample_content,
    )
    audio_bytes = file.file.read()
    stream = voice_router.handle([audio_bytes], ctx=ctx)

    if variant == "realtime_tool":
        # Realtime returns raw PCM16; wrap in a WAV container for clients.
        pcm_frames = b"".join(stream)
        if not pcm_frames:
            return Response(status_code=502, content="No audio received from Realtime")
        buf = io.BytesIO()
        sample_rate = int(os.getenv("OPENAI_REALTIME_INPUT_SAMPLE_RATE", "24000"))
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)  # 16-bit PCM
            wf.setframerate(sample_rate)
            wf.writeframes(pcm_frames)
        buf.seek(0)
        return Response(content=buf.getvalue(), media_type="audio/wav")

    return StreamingResponse(stream, media_type="audio/wav")


@app.get("/voice")
def voice_info():
    return {"message": "Use POST /voice with multipart form field 'file' to get audio response."}


# --- WebSocket streaming for text-based events (tokens) ---
# Message schema (client -> server):
# { "type": "user_text", "message": "hello", "variant": "modular", "session_id": "abc", "sample_content": false }
# Server events:
# { "type": "ack", "request_id": "...", "session_id": "...", "variant": "..." }
# { "type": "llm_token", "token": "...", "request_id": "...", "session_id": "...", "variant": "..." }
# { "type": "final", "text": "...", "request_id": "...", "session_id": "...", "variant": "..." }


def _parse_ws_context(payload: dict) -> TurnContext:
    variant = payload.get("variant") or "modular"
    session_id = payload.get("session_id") or "anon"
    sample_content = bool(payload.get("sample_content"))
    return TurnContext(variant=variant, session_id=session_id, sample_content=sample_content)


@app.websocket("/ws")
async def ws_chat(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            payload = await websocket.receive_json()
            if not isinstance(payload, dict):
                continue
            if payload.get("type") != "user_text":
                continue
            message = payload.get("message", "")
            if not message:
                continue
            ctx = _parse_ws_context(payload)
            await websocket.send_json(
                {"type": "ack", "request_id": ctx.request_id, "session_id": ctx.session_id, "variant": ctx.variant}
            )
            tokens = []
            for tok in orchestrator.respond_stream(message, ctx=ctx):
                tokens.append(tok)
                await websocket.send_json(
                    {
                        "type": "llm_token",
                        "token": tok,
                        "request_id": ctx.request_id,
                        "session_id": ctx.session_id,
                        "variant": ctx.variant,
                    }
                )
            await websocket.send_json(
                {
                    "type": "final",
                    "text": "".join(tokens),
                    "request_id": ctx.request_id,
                    "session_id": ctx.session_id,
                    "variant": ctx.variant,
                }
            )
    except WebSocketDisconnect:
        return


@app.websocket("/ws/voice")
async def ws_voice(websocket: WebSocket):
    """
    WebSocket for voice events. Client sends:
    { "type": "user_audio", "audio_b64": "<base64>", "variant": "modular", "session_id": "abc" }
    Server emits: asr_partial, asr_final, llm_token, llm_final, tts_start, tts_audio (base64), tts_end.
    """
    import base64

    await websocket.accept()
    try:
        while True:
            payload = await websocket.receive_json()
            if not isinstance(payload, dict):
                continue
            if payload.get("type") != "user_audio":
                continue
            audio_b64 = payload.get("audio_b64") or ""
            if not audio_b64:
                continue
            ctx = _parse_ws_context(payload)
            audio_bytes = base64.b64decode(audio_b64)
            await websocket.send_json(
                {"type": "ack", "request_id": ctx.request_id, "session_id": ctx.session_id, "variant": ctx.variant}
            )
            for event in voice_router.handle_events([audio_bytes], ctx=ctx):
                if event["type"] == "tts_audio" and isinstance(event.get("data"), (bytes, bytearray)):
                    event = dict(event)
                    event["data_b64"] = base64.b64encode(event.pop("data")).decode("ascii")
                await websocket.send_json(event)
    except WebSocketDisconnect:
        return
