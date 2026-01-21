"""
Modular OpenAI providers for ASR, LLM, and TTS.

These use OpenAI APIs but keep the stages separate so the orchestrator can
apply safety, retrieval, and routing independently. Streaming helpers are
provided as placeholders for when streaming STT/TTS endpoints are available.
"""
from __future__ import annotations

import io
import os
from typing import Iterable, Iterator, Optional

from openai import OpenAI

from mori_ai.providers.base import ASRClient, ASRPartial, LLMClient, Retriever, TTSClient
from mori_ai.providers.stubs import StubRetriever


class OpenAILLM(LLMClient):
    def __init__(self, model: Optional[str] = None, api_key: Optional[str] = None):
        self.model = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is required for OpenAI LLM usage")
        self.client = OpenAI(api_key=self.api_key)

    def stream(self, system_prompt: str, user_text: str, retrieved: Optional[str] = None) -> Iterator[str]:
        messages = [{"role": "system", "content": system_prompt}]
        if retrieved:
            messages.append({"role": "system", "content": f"Context: {retrieved}"})
        messages.append({"role": "user", "content": user_text})

        resp = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            stream=True,
        )
        for chunk in resp:
            if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                for piece in chunk.choices[0].delta.content:
                    yield piece


class OpenAIASR(ASRClient):
    """
    Simple non-streaming ASR using OpenAI Whisper. For true streaming, a Realtime
    ASR client should be used. This provides a minimal modular path.
    """

    def __init__(self, model: Optional[str] = None, api_key: Optional[str] = None):
        self.model = model or os.getenv("OPENAI_ASR_MODEL", "whisper-1")
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is required for OpenAI ASR usage")
        self.client = OpenAI(api_key=self.api_key)

    def transcribe_stream(self, audio_chunks: Iterable[bytes]) -> Iterator[ASRPartial]:
        # Aggregate chunks; for real streaming replace with streaming endpoint when available.
        buf = io.BytesIO()
        for c in audio_chunks:
            buf.write(c)
        buf.seek(0)
        try:
            resp = self.client.audio.transcriptions.create(
                model="whisper-1",
                file=("audio.wav", buf, "audio/wav"),
            )
            yield ASRPartial(text=resp.text, is_final=True, confidence=None)
        except Exception:
            yield ASRPartial(text="(asr error)", is_final=True, confidence=0.0)


class OpenAITTS(TTSClient):
    def __init__(self, model: Optional[str] = None, api_key: Optional[str] = None, voice: Optional[str] = None):
        self.model = model or os.getenv("OPENAI_TTS_MODEL", "gpt-4o-mini-tts")
        self.voice = voice or os.getenv("OPENAI_TTS_VOICE", "alloy")
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is required for OpenAI TTS usage")
        self.client = OpenAI(api_key=self.api_key)

    def stream(self, text_chunks: Iterable[str]) -> Iterator[bytes]:
        full_text = "".join(text_chunks)
        try:
            resp = self.client.audio.speech.create(
                model=self.model,
                voice=self.voice,
                input=full_text,
                response_format="wav",
            )
            for chunk in resp.iter_bytes():
                yield chunk
        except Exception:
            yield b"(tts error)"


def openai_llm_and_retriever() -> tuple[LLMClient, Retriever]:
    return OpenAILLM(), StubRetriever()


# --- Streaming placeholders for future OpenAI audio streaming support ---


class StreamingOpenAIASR(ASRClient):
    """
    Placeholder for streaming STT. When OpenAI exposes streaming ASR,
    replace this implementation to yield partials/finals incrementally.
    """

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is required for OpenAI ASR usage")

    def transcribe_stream(self, audio_chunks: Iterable[bytes]) -> Iterator[ASRPartial]:
        # TODO: implement streaming STT when available. Yielding stub partial/final.
        yield ASRPartial(text="(streaming asr partial placeholder)", is_final=False, confidence=None)
        yield ASRPartial(text="(streaming asr final placeholder)", is_final=True, confidence=None)


class StreamingOpenAITTS(TTSClient):
    """
    Placeholder for streaming TTS. When OpenAI exposes streaming TTS,
    replace this implementation to yield audio chunks as they arrive.
    """

    def __init__(self, api_key: Optional[str] = None, voice: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.voice = voice or os.getenv("OPENAI_TTS_VOICE", "alloy")
        self.model = model or os.getenv("OPENAI_TTS_MODEL", "gpt-4o-mini-tts")
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is required for OpenAI TTS usage")

    def stream(self, text_chunks: Iterable[str]) -> Iterator[bytes]:
        # TODO: implement streaming TTS when available. Yielding placeholder audio.
        yield b"(streaming tts audio placeholder)"
