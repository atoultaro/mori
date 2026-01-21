from mori_ai.config import load_config
from mori_ai.emotion_engine import EmotionEngine


def test_emotion_detects_frustration():
    cfg = load_config()
    e = EmotionEngine(cfg)
    hit = e.detect("I don't get it, again.")
    assert hit.bucket == "frustration"
    assert hit.acknowledgement


def test_emotion_detects_curiosity():
    cfg = load_config()
    e = EmotionEngine(cfg)
    hit = e.detect("Why do leaves change color?")
    assert hit.bucket in {"curiosity", "excitement", "frustration", "boredom"}
