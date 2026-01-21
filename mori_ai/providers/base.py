"""
Provider interface definitions for ASR, LLM, TTS, and retrieval.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Iterable, Iterator, Optional


@dataclass
class ASRPartial:
    text: str
    is_final: bool = False
    confidence: Optional[float] = None


class ASRClient(ABC):
    """Streaming ASR interface."""

    @abstractmethod
    def transcribe_stream(self, audio_chunks: Iterable[bytes]) -> Iterator[ASRPartial]:
        raise NotImplementedError


class LLMClient(ABC):
    """Streaming LLM interface."""

    @abstractmethod
    def stream(self, system_prompt: str, user_text: str, retrieved: Optional[str] = None) -> Iterator[str]:
        raise NotImplementedError


class TTSClient(ABC):
    """Streaming TTS interface."""

    @abstractmethod
    def stream(self, text_chunks: Iterable[str]) -> Iterator[bytes]:
        raise NotImplementedError


class Retriever(ABC):
    """Context retriever interface."""

    @abstractmethod
    def retrieve(self, user_text: str) -> Optional[str]:
        raise NotImplementedError


class VoicePipeline(ABC):
    """End-to-end voice pipeline (e.g., OpenAI Voice) that handles ASR+LLM+TTS internally."""

    @abstractmethod
    def run(self, audio_chunks: Iterable[bytes]) -> Iterator[bytes]:
        raise NotImplementedError
