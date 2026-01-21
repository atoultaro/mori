"""
Stub provider implementations for local demos.
"""
from __future__ import annotations

from typing import Iterable, Iterator, Optional

from mori_ai.providers.base import ASRClient, ASRPartial, LLMClient, Retriever, TTSClient, VoicePipeline


class StubLLM(LLMClient):
    def stream(self, system_prompt: str, user_text: str, retrieved: Optional[str] = None) -> Iterator[str]:
        # Simple echo with retrieval sprinkled in for demo purposes.
        prefix = "Here's something about that: "
        if retrieved:
            prefix = f"I remember this: {retrieved}. "
        for part in [prefix, user_text]:
            yield part


class StubRetriever(Retriever):
    def retrieve(self, user_text: str) -> Optional[str]:
        return None


class StubASR(ASRClient):
    def transcribe_stream(self, audio_chunks: Iterable[bytes]) -> Iterator[ASRPartial]:
        # Emit a partial then final for demo purposes.
        yield ASRPartial(text="(partial transcription stub)", is_final=False, confidence=0.0)
        yield ASRPartial(text="(audio transcription stub)", is_final=True, confidence=0.0)


class StubTTS(TTSClient):
    def stream(self, text_chunks: Iterable[str]) -> Iterator[bytes]:
        for chunk in text_chunks:
            yield chunk.encode("utf-8")


class StubVoicePipeline(VoicePipeline):
    def run(self, audio_chunks: Iterable[bytes]) -> Iterator[bytes]:
        # No real processing; emits a canned response audio payload placeholder.
        yield b"(voice pipeline stub response)"
