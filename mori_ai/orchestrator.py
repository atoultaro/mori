"""
Core orchestrator wiring policy, emotion, retrieval, and LLM streaming.
"""
from __future__ import annotations

from typing import Dict, Iterator, Optional

from mori_ai.context import TurnContext
from mori_ai.emotion_engine import EmotionEngine
from mori_ai.memory import SessionMemory
from mori_ai.policy_engine import PolicyEngine
from mori_ai.providers.base import LLMClient, Retriever
from mori_ai import observability as obs


class MoriOrchestrator:
    def __init__(self, cfg: Dict, llm: LLMClient, retriever: Retriever, memory: SessionMemory | None = None):
        self.cfg = cfg
        self.policy = PolicyEngine(cfg)
        self.emotion = EmotionEngine(cfg)
        self.llm = llm
        self.retriever = retriever
        self.memory = memory or SessionMemory()
        self.system_prompt = self._build_system_prompt()
        self.latency_cfg = cfg.get("latency", {})

    def _build_system_prompt(self) -> str:
        character = self.cfg.get("character", {})
        personality = self.cfg.get("personality", {})
        tone = personality.get("tone", {})
        styles = tone.get("style", [])
        style_str = ", ".join(styles) if styles else "friendly"
        return (
            f"You are {character.get('name', 'Mori')}, a {character.get('role', 'curious companion')}."
            f" Audience: {character.get('audience', 'children')}."
            f" Tone: {style_str}. Avoid policy language. Never invent facts."
            " If something is unsafe, refuse gently and redirect."
        )

    def respond_stream(self, user_text: str, ctx: Optional[TurnContext] = None) -> Iterator[str]:
        context = ctx or TurnContext()
        start_ms = obs.now_ms()
        policy = self.policy.evaluate(user_text)
        if not policy.allowed:
            obs.record_refusal(policy.category or "unknown", context.variant)
            obs.log_event(
                "refusal",
                data={
                    "request_id": context.request_id,
                    "session_id": context.session_id,
                    "variant": context.variant,
                    "category": policy.category,
                    "user_text": user_text,
                },
                sample_content=context.sample_content,
            )
            yield policy.response_text or ""
            obs.REQUEST_DURATION_MS.labels(context.variant).observe(
                (obs.now_ms() - start_ms)
            )
            return

        emo = self.emotion.detect(user_text)
        if emo.acknowledgement:
            yield emo.acknowledgement + " "

        memory_context = self.memory.get_context(context.session_id, max_items=4)
        retrieved = self.retriever.retrieve(user_text)
        combined_context = "\n".join(filter(None, [memory_context, retrieved]))
        obs.log_event(
            "turn_start",
            data={
                "request_id": context.request_id,
                "session_id": context.session_id,
                "variant": context.variant,
                "user_text": user_text,
                "retrieval_used": bool(combined_context),
            },
            sample_content=context.sample_content,
        )
        tokens = []
        for tok in self.llm.stream(self.system_prompt, user_text, retrieved=combined_context or None):
            tokens.append(tok)
            yield tok
        obs.REQUEST_DURATION_MS.labels(context.variant).observe(
            (obs.now_ms() - start_ms)
        )
        full_reply = "".join(tokens)
        # update memory
        self.memory.add_turn(context.session_id, "user", user_text)
        self.memory.add_turn(context.session_id, "assistant", full_reply)

    def respond(self, user_text: str, max_chars: Optional[int] = None, ctx: Optional[TurnContext] = None) -> str:
        chunks = []
        for c in self.respond_stream(user_text, ctx=ctx):
            chunks.append(c)
            if max_chars and sum(len(x) for x in chunks) >= max_chars:
                break
        return "".join(chunks)
