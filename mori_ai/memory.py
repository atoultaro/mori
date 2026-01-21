"""
Simple in-memory session memory for short-term context.
Not suitable for multi-process deployment without external store.
"""
from __future__ import annotations

from collections import deque
from typing import Deque, Dict, List, Tuple


class SessionMemory:
    def __init__(self, max_turns: int = 8):
        self.max_turns = max_turns
        self.store: Dict[str, Deque[Tuple[str, str]]] = {}

    def add_turn(self, session_id: str, role: str, text: str) -> None:
        if session_id not in self.store:
            self.store[session_id] = deque(maxlen=self.max_turns)
        self.store[session_id].append((role, text))

    def get_context(self, session_id: str, max_items: int | None = None) -> str:
        if session_id not in self.store:
            return ""
        items: List[Tuple[str, str]] = list(self.store[session_id])
        if max_items is not None:
            items = items[-max_items:]
        lines = []
        for role, text in items:
            lines.append(f"{role}: {text}")
        return "\n".join(lines)
