"""Voice lists for reader settings — Edge (online) and compile-time offline engines."""
from __future__ import annotations

import json
import os
from pathlib import Path

from .tts_engines import resolve_voice_sample


def list_xtts_voices(voices_dir: Path | None = None) -> list[dict]:
    """Audiobook-maker voice folders (sample.wav under each id)."""
    raw = voices_dir or os.environ.get("XTTS_VOICES_DIR", "")
    root = Path(raw) if raw else None
    if not root or not root.is_dir():
        return []
    out = []
    for d in sorted(root.iterdir()):
        if not d.is_dir():
            continue
        if resolve_voice_sample(root, d.name):
            out.append({"id": d.name, "label": d.name.replace(".", " · ")})
    return out


def list_sbv2_styles(model_dir: Path | None = None) -> list[dict]:
    """Style-Bert-VITS2 emotion/style names from model config.json."""
    raw = model_dir or os.environ.get("SBV2_MODEL_DIR", "model_assets")
    root = Path(raw)
    cfg_path = None
    if (root / "config.json").exists():
        cfg_path = root / "config.json"
    else:
        for child in sorted(root.glob("*")):
            if child.is_dir() and (child / "config.json").exists():
                cfg_path = child / "config.json"
                break
    if cfg_path is None:
        return [{"id": "default", "label": "default"}]
    try:
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        styles = cfg.get("data", {}).get("style2id", {})
        if styles:
            return [{"id": k, "label": k} for k in styles]
    except (OSError, json.JSONDecodeError):
        pass
    return [{"id": "default", "label": "default"}]


def offline_voice_catalog() -> dict:
    en = list_xtts_voices()
    jp = list_sbv2_styles()
    return {
        "en": en,
        "jp": jp,
        "en_default": os.environ.get("EN_TTS_VOICE", "angie.F"),
        "jp_default": os.environ.get("JP_TTS_STYLE", "Neutral"),
        "xtts_voices_dir": os.environ.get("XTTS_VOICES_DIR", ""),
        "sbv2_model_dir": os.environ.get("SBV2_MODEL_DIR", ""),
    }
