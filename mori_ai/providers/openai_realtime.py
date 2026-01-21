"""
OpenAI Realtime Voice provider.

Supports a full-pipeline path (ASR+LLM+TTS handled by the Realtime model).
For the modular path (ASR/TTS only), use a separate ASR/TTS provider and call
your orchestrator; keep this class for the end-to-end variant.
"""
from __future__ import annotations

import base64
import io
import json
import logging
import os
import wave
from typing import Iterable, Iterator, Optional

from websocket import create_connection

from mori_ai.providers.base import VoicePipeline

logger = logging.getLogger("mori.realtime")


class OpenAIRealtimePipeline(VoicePipeline):
    """
    Full Realtime pipeline. Uses async client; wraps in a synchronous interface
    by running the async session in an event loop for callers that expect an
    iterator of audio bytes.
    """

    def __init__(
        self,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        input_audio_format: Optional[str] = None,
        output_audio_format: Optional[str] = None,
        input_sample_rate: Optional[int] = None,
    ):
        self.model = model or os.getenv("OPENAI_REALTIME_MODEL", "gpt-4o-realtime-preview-2024-12-17")
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is required for OpenAI Realtime")
        self.input_audio_format = input_audio_format or os.getenv("OPENAI_REALTIME_INPUT_FORMAT", "wav")
        self.output_audio_format = output_audio_format or os.getenv("OPENAI_REALTIME_OUTPUT_FORMAT", "wav")
        self.input_sample_rate = int(os.getenv("OPENAI_REALTIME_INPUT_SAMPLE_RATE", input_sample_rate or 24000))
        self.voice = os.getenv("OPENAI_REALTIME_VOICE", "alloy")
        self.output_modalities = (os.getenv("OPENAI_REALTIME_OUTPUT_MODALITIES", "audio,text").split(","))
        self.input_mime = os.getenv("OPENAI_REALTIME_INPUT_MIME", "audio/pcm")
        self.output_mime = os.getenv("OPENAI_REALTIME_OUTPUT_MIME", "audio/pcm")

    def run(self, audio_chunks: Iterable[bytes]) -> Iterator[bytes]:
        """
        Synchronous wrapper around a Realtime WebSocket session.
        Sends a session.update with formats/rates, audio append/commit, response.create,
        and logs non-delta events. Times out after a small number of messages to avoid hanging.
        """
        try:
            ws = self._open_ws()
        except Exception:
            logger.exception("realtime_ws_connect_error")
            yield b"(realtime pipeline placeholder audio)"
            return

        audio_bytes = b"".join(audio_chunks)
        audio_payload, input_format = self._prepare_audio(audio_bytes)

        try:
            # Ask server VAD not to auto-create responses; if this fails, continue with defaults.
            try:
                ws.send(
                    json.dumps(
                        {
                            "type": "session.update",
                            "session": {
                                "turn_detection": {
                                    "type": "server_vad",
                                    "create_response": False,
                                    "interrupt_response": False,
                                }
                            },
                        }
                    )
                )
            except Exception:
                logger.info("realtime_session_update_skipped")
            # Append audio buffer (server VAD will detect end; skip explicit commit to avoid empty-buffer errors)
            ws.send(
                json.dumps(
                    {
                        "type": "input_audio_buffer.append",
                        "audio": base64.b64encode(audio_payload).decode("ascii"),
                    }
                )
            )
            ws.send(
                json.dumps(
                    {
                        "type": "response.create",
                        "response": {
                            "modalities": self.output_modalities,
                        },
                    }
                )
            )

            message_budget = 200  # avoid infinite hang
            yielded_audio = False
            for msg in ws:
                if not msg:
                    continue
                if isinstance(msg, (bytes, bytearray)):
                    # Some servers may emit binary audio frames directly.
                    yielded_audio = True
                    yield bytes(msg)
                    continue
                message_budget -= 1
                if message_budget <= 0:
                    logger.warning("realtime_message_budget_exceeded")
                    break
                try:
                    data = json.loads(msg)
                except Exception:
                    continue
                mtype = data.get("type")
                if mtype == "error":
                    logger.error("realtime_error %s", data)
                    break
                if mtype == "response.done":
                    logger.info("realtime_event %s %s", mtype, data)
                    break
                if mtype in {"response.audio.delta", "response.output_audio.delta"}:
                    delta = data.get("delta")
                    if isinstance(delta, str):
                        try:
                            yield base64.b64decode(delta)
                            yielded_audio = True
                        except Exception:
                            continue
                else:
                    logger.info("realtime_event %s %s", mtype, data)
            if not yielded_audio:
                logger.warning("realtime_no_audio_delta_received")
        except Exception:
            logger.exception("realtime_session_error")
            yield b"(realtime pipeline placeholder audio)"
        finally:
            try:
                ws.close()
            except Exception:
                pass

    def _open_ws(self):
        url = f"wss://api.openai.com/v1/realtime?model={self.model}"
        headers = [
            f"Authorization: Bearer {self.api_key}",
            "OpenAI-Beta: realtime=v1",
        ]
        logger.info(
            "realtime_ws_connect",
            extra={"url": url, "input_format": self.input_audio_format, "output_format": self.output_audio_format},
        )
        return create_connection(url, header=headers)

    def _prepare_audio(self, audio_bytes: bytes) -> tuple[bytes, str]:
        """
        Convert WAV to PCM16 if input format is wav; otherwise pass through.
        """
        fmt = (self.input_audio_format or "").lower()
        if fmt != "wav":
            return audio_bytes, fmt

        try:
            with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
                if wf.getsampwidth() != 2:
                    logger.warning("wav_not_pcm16", extra={"sampwidth": wf.getsampwidth()})
                if wf.getframerate() != self.input_sample_rate:
                    logger.warning(
                        "wav_sample_rate_mismatch",
                        extra={"wav_rate": wf.getframerate(), "expected": self.input_sample_rate},
                    )
                pcm = wf.readframes(wf.getnframes())
            return pcm, "pcm16"
        except Exception:
            logger.exception("wav_decode_error")
            return audio_bytes, fmt
