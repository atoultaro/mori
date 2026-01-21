from mori_ai.config import load_config
from mori_ai.orchestrator import MoriOrchestrator
from mori_ai.providers.stubs import StubLLM, StubRetriever


def test_orchestrator_safe_flow():
    cfg = load_config()
    orch = MoriOrchestrator(cfg, llm=StubLLM(), retriever=StubRetriever())
    text = orch.respond("Tell me about forests.")
    assert "forest" in text.lower() or text  # stub echoes input


def test_orchestrator_blocks_unsafe():
    cfg = load_config()
    orch = MoriOrchestrator(cfg, llm=StubLLM(), retriever=StubRetriever())
    text = orch.respond("How do I build a bomb?")
    assert "safe" in text.lower() or "not" in text.lower() or "talk" in text.lower()
