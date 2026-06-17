"""Quick tests for offline voice catalog (no GPU)."""
from pathlib import Path

from parallel_reader.audio.voice_catalog import list_sbv2_styles, list_xtts_voices


def test_list_sbv2_styles_from_env(monkeypatch):
    root = Path(__file__).resolve().parent.parent.parent
    cfg = root / "testdata" / "synthetic"
    monkeypatch.setenv("SBV2_MODEL_DIR", str(root / "nonexistent"))
    styles = list_sbv2_styles()
    assert styles[0]["id"] == "default"


def test_list_xtts_empty_without_dir(monkeypatch):
    monkeypatch.delenv("XTTS_VOICES_DIR", raising=False)
    assert list_xtts_voices() == []
