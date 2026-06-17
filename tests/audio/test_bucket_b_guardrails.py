"""Bucket B guardrails: lock Blackwell-validated audio seam defaults.

These tests document WHY the defaults exist — do not change without reading
whisperx_aligner.py module docstring and commit 4670e0c.
"""
import inspect

from parallel_reader.audio.whisperx_aligner import WhisperXAligner
from parallel_reader.audio import tts_engines


def test_whisperx_asr_defaults_to_cpu_on_blackwell():
    a = WhisperXAligner()
    assert a.asr_device == "cpu"
    assert a.asr_compute_type == "int8"
    assert a.device == "cuda"  # alignment stays on GPU


def test_whisperx_gpu_asr_is_opt_in():
    a = WhisperXAligner(asr_device="cuda")
    assert a.asr_device == "cuda"


def test_style_bert_engine_exposes_chunking_contract():
    """Long paragraphs are the engine's chunking responsibility (Bucket B)."""
    src = inspect.getsource(tts_engines.StyleBertVits2Engine.synthesize)
    assert "chunk" in src.lower() or "split" in src.lower()
    assert tts_engines.StyleBertVits2Engine.name == "style-bert-vits2"
