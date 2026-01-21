"""
Simple emotion heuristic engine.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional


@dataclass(frozen=True)
class EmotionHit:
    bucket: Optional[str]
    acknowledgement: Optional[str]


class EmotionEngine:
    def __init__(self, cfg: Dict):
        self.cfg = cfg
        self.emotions = cfg.get("personality", {}).get("emotion", {})
        self.buckets = self.emotions.get("buckets", {})
        self.order = ["frustration", "boredom", "excitement", "curiosity"]

    def detect(self, user_text: str) -> EmotionHit:
        raw = (user_text or "").strip()
        t = raw.lower()
        for bucket in self.order:
            bcfg = self.buckets.get(bucket, {})
            needles = [x.lower() for x in bcfg.get("lexical_any", [])]
            for n in needles:
                if n == "!" and "!" in raw:
                    return EmotionHit(bucket, bcfg.get("acknowledgement"))
                if n == "?" and raw.endswith("?"):
                    return EmotionHit(bucket, bcfg.get("acknowledgement"))
                if n and n in t:
                    return EmotionHit(bucket, bcfg.get("acknowledgement"))
        return EmotionHit(None, None)
