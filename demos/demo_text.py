"""
Simple text demo that streams Mori's response to stdin messages.
"""
from mori_ai.config import load_config
from mori_ai.orchestrator import MoriOrchestrator
from mori_ai.providers.stubs import StubLLM, StubRetriever


def main() -> None:
    cfg = load_config()
    orch = MoriOrchestrator(cfg, llm=StubLLM(), retriever=StubRetriever())
    print("Mori text demo. Type 'quit' to exit.\n")
    while True:
        user = input("You: ").strip()
        if user.lower() in {"quit", "exit"}:
            break
        print("Mori: ", end="", flush=True)
        for chunk in orch.respond_stream(user):
            print(chunk, end="", flush=True)
        print()


if __name__ == "__main__":
    main()
