# STATUS (2026-06-15 — host machine verified)

## Phases

| Phase | State |
|---|---|
| 1–3 Compiler + reader + LLM analysis | **Complete** |
| 4 Audio (stage5 + GPU seams) | **Complete on RTX 5090** (WhisperX CPU-ASR + SBV2 TTS) |
| 5 SRS (FSRS, sync, Anki export) | **Complete** (genanki host-verified) |

## Test gate (host)

- **129+ pytest** (incl. `tests/host/`, `tests/audio/test_bucket_b_guardrails.py`, `tests/test_micro_book.py`)
- **16 vitest** PWA component tests
- Mock e2e + evals: **PASS** (98.3% alignment)
- Live Gemini analysis: **PASS** (liberty recall **46.7%**)
- Live Ollama `/ask` + cache: **PASS**

## Interactive fixtures

- `testdata/synthetic/` — full eval book (60 alignment groups)
- `testdata/micro/` — **2-sentence EPUB** for quick tap/lookup smoke (`make micro-serve`)
- `testdata/audio/` — short EN/JP samples for WhisperX + TTS host contract tests

## Remaining (non-blocking)

- Phone QA over Tailscale (`docs/qa-phone.md`)
- Real owned JP+EN book pair compile (drop EPUBs + `inspect-epub`)
- Synthetic book live generation (`scripts/generate_synthetic_book.py`)
