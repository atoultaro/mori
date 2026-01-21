"""
Structured logging, metrics, and tracing helpers.
"""
from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, Optional

from prometheus_client import Counter, Histogram

try:
    from opentelemetry import trace
    _tracer = trace.get_tracer(__name__)
except Exception:  # pragma: no cover - optional dependency safety
    _tracer = None

logger = logging.getLogger("mori")
logging.basicConfig(level=logging.INFO)

# Metrics with variant labels
LLM_LATENCY_MS = Histogram(
    "mori_llm_first_token_ms", "LLM first token latency (ms)", ["variant"]
)
ASR_FIRST_PARTIAL_MS = Histogram(
    "mori_asr_first_partial_ms", "ASR first partial latency (ms)", ["variant"]
)
TTS_FIRST_AUDIO_MS = Histogram(
    "mori_tts_first_audio_ms", "TTS first audio latency (ms)", ["variant"]
)
REQUEST_DURATION_MS = Histogram(
    "mori_request_duration_ms", "End-to-end request duration (ms)", ["variant"]
)
REFUSAL_COUNTER = Counter(
    "mori_refusals_total", "Total refusals", ["category", "variant"]
)


def now_ms() -> int:
    return int(time.time() * 1000)


def log_event(event_type: str, *, data: Dict[str, Any], sample_content: bool = False) -> None:
    payload = {
        "event": event_type,
        **data,
    }
    if not sample_content:
        payload.pop("user_text", None)
        payload.pop("llm_output", None)
    logger.info(json.dumps(payload))


def record_refusal(category: str, variant: str) -> None:
    REFUSAL_COUNTER.labels(category=category or "unknown", variant=variant).inc()


class Span:
    """Context manager wrapper for optional OpenTelemetry spans."""

    def __init__(self, name: str):
        self.name = name
        self._span = None

    def __enter__(self):
        if _tracer:
            self._span = _tracer.start_span(self.name)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self._span:
            self._span.end()


def start_span(name: str) -> Span:
    return Span(name)


def set_level(level: int) -> None:
    logger.setLevel(level)
