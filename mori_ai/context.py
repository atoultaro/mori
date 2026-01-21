"""
Lightweight request/turn context for observability and routing.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Optional


def _default_id() -> str:
    return uuid.uuid4().hex


@dataclass
class TurnContext:
    variant: str = "modular"  # e.g., modular or realtime_tool
    session_id: str = "anon"
    request_id: str = ""
    sample_content: bool = False

    def __post_init__(self) -> None:
        if not self.request_id:
            object.__setattr__(self, "request_id", _default_id())
