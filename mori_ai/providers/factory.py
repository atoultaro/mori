"""
Provider factory to pick implementations based on configuration/env.
"""
from __future__ import annotations

import os
from typing import Tuple

from mori_ai.providers.base import ASRClient, LLMClient, Retriever, TTSClient, VoicePipeline
from mori_ai.providers.modular_openai import (
    OpenAIASR,
    OpenAILLM,
    OpenAITTS,
    StreamingOpenAIASR,
    StreamingOpenAITTS,
)
from mori_ai.providers.openai_realtime import OpenAIRealtimePipeline
from mori_ai.providers.stubs import StubASR, StubLLM, StubRetriever, StubTTS


def llm_and_retriever() -> Tuple[LLMClient, Retriever]:
    # Choose OpenAI LLM if key is present; otherwise stubs.
    if os.getenv("OPENAI_API_KEY"):
        return OpenAILLM(), StubRetriever()
    return StubLLM(), StubRetriever()


def voice_pipeline(variant: str) -> VoicePipeline:
    """
    For variant 'realtime_tool', use OpenAI Realtime full pipeline.
    For variant 'modular', you likely want ASR/TTS-only path; placeholder uses Realtime as well.
    """
    api_key = os.getenv("OPENAI_API_KEY")
    model = os.getenv("OPENAI_REALTIME_MODEL", "gpt-4o-realtime-preview-2024-12-17")
    if variant == "realtime_tool":
        return OpenAIRealtimePipeline(model=model, api_key=api_key)
    # Modular path: use ASR/TTS separately; returning TTS stub for now since orchestrator is text-centric.
    return OpenAIRealtimePipeline(model=model, api_key=api_key)


def modular_asr_tts(streaming: bool = False) -> tuple[ASRClient, TTSClient]:
    if os.getenv("OPENAI_API_KEY"):
        if streaming:
            return StreamingOpenAIASR(), StreamingOpenAITTS()
        return OpenAIASR(), OpenAITTS()
    return StubASR(), StubTTS()
