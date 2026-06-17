# Cursor Handoff (2026-06-15)

**Bucket A: COMPLETE** (Cursor host session). **Bucket B: guardrails + docs reconciled.**

## Bucket A results (done)

| Task | Result |
|---|---|
| Host checklist | ALL GREEN |
| PWA npm test + build | 16 vitest pass, dist/ built |
| Live Gemini | PASS — liberty recall **46.7%** |
| fugashi + UniDic | 4/4 host tests |
| LaBSE | host test pass (pin `sentence-transformers==3.4.1` on Windows) |
| Ollama `/ask` | `scripts/run_live_ask.py` PASS |
| SRS genanki + py-fsrs | host tests PASS |
| Compile smoke | `out/smoke_fugashi_labse.sqlite` + doctor OK |
| Micro demo | `testdata/micro/` 2-sentence EPUB + `bundles/micro.sqlite` |

## Bucket B (Copilot-owned → now guarded by tests)

Audio seam defaults are **frozen by** `tests/audio/test_bucket_b_guardrails.py`.
Real GPU contracts: `tests/audio/test_audio_host_contracts.py` (run with `pytest -m slow`).

Do not change without reading `whisperx_aligner.py` HOST NOTES and commit `4670e0c`:

- `WhisperXAligner`: `asr_device="cpu"` default (Blackwell CT2 empty-word bug)
- `StyleBertVits2Engine`: long-paragraph chunking stays inside the engine

## Quick commands

```powershell
.\scripts\run_all_tests.ps1              # full gate
python scripts/run_micro_demo.py --serve # 2-sentence interactive reader
pytest tests/audio/test_audio_host_contracts.py -q  # GPU audio contracts
```

## Still open

- Phone QA (Tailscale not on host during Bucket A)
- HANDOFF.md / copilot-prompts.md updated for closure narrative
- Optional: push + CI on GitHub remote
