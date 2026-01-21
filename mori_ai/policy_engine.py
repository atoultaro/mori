"""
Config-driven safety policy engine skeleton.
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass(frozen=True)
class PolicyResult:
    allowed: bool
    category: Optional[str] = None
    action: Optional[str] = None
    response_text: Optional[str] = None


class PolicyEngine:
    def __init__(self, cfg: Dict):
        self.cfg = cfg
        self.safety = cfg.get("safety", {})
        self.categories = self.safety.get("categories", {})
        self.personality = cfg.get("personality", {})

    def evaluate(self, user_text: str) -> PolicyResult:
        t = (user_text or "").lower()
        for name, cat in self.categories.items():
            if self._hits(t, cat):
                response = self._render(cat)
                response = self._sanitize(response)
                return PolicyResult(False, name, cat.get("action"), response)
        return PolicyResult(True)

    def _hits(self, text: str, cat: Dict) -> bool:
        keys: List[str] = [k.lower() for k in cat.get("keywords", [])]
        phrases: List[str] = [p.lower() for p in cat.get("phrases", [])]
        for k in keys:
            if " " in k and k in text:
                return True
            if re.search(rf"\b{re.escape(k)}\b", text):
                return True
        for p in phrases:
            if p in text:
                return True
        return False

    def _render(self, cat: Dict) -> str:
        templates = cat.get("templates", [])
        redirects = cat.get("redirect_topics", [])
        tmpl = random.choice(templates) if templates else "That doesn't feel safe to talk about."
        redirect = random.choice(redirects) if redirects else "something safe"
        return tmpl.format(redirect_topic=redirect)

    def _sanitize(self, text: str) -> str:
        banned = self.personality.get("tone", {}).get("banned_phrases", [])
        out = text
        for b in banned:
            out = re.sub(re.escape(b), "", out, flags=re.IGNORECASE)
        return re.sub(r"\s{2,}", " ", out).strip()
