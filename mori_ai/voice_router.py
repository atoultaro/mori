"""
Voice router to handle modular vs realtime-tool variants.
"""
from __future__ import annotations

from typing import Iterable, Iterator

from mori_ai.context import TurnContext
from mori_ai.orchestrator import MoriOrchestrator
from mori_ai.providers.base import ASRClient, TTSClient, VoicePipeline


class VoiceRouter:
    def __init__(
        self,
        orchestrator: MoriOrchestrator,
        asr: ASRClient,
        tts: TTSClient,
        realtime: VoicePipeline,
    ):
        self.orchestrator = orchestrator
        self.asr = asr
        self.tts = tts
        self.realtime = realtime

    def handle(self, audio_chunks: Iterable[bytes], ctx: TurnContext) -> Iterator[bytes]:
        """
        Route audio depending on variant.
        - realtime_tool: full Realtime pipeline handles ASR+LLM+TTS.
        - modular: ASR -> orchestrator -> TTS.
        """
        if ctx.variant == "realtime_tool":
            yield from self.realtime.run(audio_chunks)
            return

        # Modular path
        transcript = ""
        for partial in self.asr.transcribe_stream(audio_chunks):
            transcript = partial.text
            if partial.is_final:
                break

        reply_text = self.orchestrator.respond(transcript, ctx=ctx)
        yield from self.tts.stream([reply_text])

    def handle_events(self, audio_chunks: Iterable[bytes], ctx: TurnContext) -> Iterator[dict]:
        """
        Yield event dicts for ASR partial/final, LLM tokens, and TTS start/end/audio (base64 bytes suggested).
        This is useful for WebSocket clients to mirror ChatGPT-style text alongside audio.
        """
        if ctx.variant == "realtime_tool":
            yield {"type": "tts_start", "request_id": ctx.request_id, "session_id": ctx.session_id, "variant": ctx.variant}
            for frame in self.realtime.run(audio_chunks):
                yield {
                    "type": "tts_audio",
                    "data": frame,
                    "request_id": ctx.request_id,
                    "session_id": ctx.session_id,
                    "variant": ctx.variant,
                }
            yield {"type": "tts_end", "request_id": ctx.request_id, "session_id": ctx.session_id, "variant": ctx.variant}
            return

        # Modular path
        transcript = ""
        for partial in self.asr.transcribe_stream(audio_chunks):
            event_type = "asr_final" if partial.is_final else "asr_partial"
            yield {
                "type": event_type,
                "text": partial.text,
                "confidence": partial.confidence,
                "request_id": ctx.request_id,
                "session_id": ctx.session_id,
                "variant": ctx.variant,
            }
            transcript = partial.text or transcript
            if partial.is_final:
                break

        yield {"type": "llm_start", "request_id": ctx.request_id, "session_id": ctx.session_id, "variant": ctx.variant}
        tokens = []
        for tok in self.orchestrator.respond_stream(transcript, ctx=ctx):
            tokens.append(tok)
            yield {
                "type": "llm_token",
                "token": tok,
                "request_id": ctx.request_id,
                "session_id": ctx.session_id,
                "variant": ctx.variant,
            }
        full_text = "".join(tokens)
        yield {
            "type": "llm_final",
            "text": full_text,
            "request_id": ctx.request_id,
            "session_id": ctx.session_id,
            "variant": ctx.variant,
        }

        yield {"type": "tts_start", "request_id": ctx.request_id, "session_id": ctx.session_id, "variant": ctx.variant}
        for audio in self.tts.stream([full_text]):
            yield {
                "type": "tts_audio",
                "data": audio,
                "request_id": ctx.request_id,
                "session_id": ctx.session_id,
                "variant": ctx.variant,
            }
        yield {"type": "tts_end", "request_id": ctx.request_id, "session_id": ctx.session_id, "variant": ctx.variant}
