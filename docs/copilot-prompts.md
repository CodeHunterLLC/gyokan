# Copilot prompt pack — one surgical prompt per remaining host task

**2026-06-15:** Tasks 1–6, 8–9, 10 (partial) verified on host. Still open: **7 Phone QA**, owned-book compile, live synthbook generation.

Run `python3 scripts/host_checklist.py` first; do tasks top-to-bottom. Each
prompt is self-contained — paste it as-is. Keep sessions single-task to
minimize credit burn; the acceptance criterion tells you when to stop.

---

## 1. Environment + suite green

> Read CLAUDE.md and HANDOFF.md (skim docs/SPEC.md §3-§5). Create a Python
> 3.11+ venv, `pip install pytest fastapi 'uvicorn[standard]' httpx requests
> python-dotenv genanki fsrs`, then run `pytest -q`. tests/host/ suites
> auto-activate as deps appear — fix only what fails; do not modify test
> assertions except tests/host/test_pyfsrs_host.py tolerances if FSRS
> versions have drifted (read its docstring first).
> ACCEPT: `pytest -q` fully green including tests/host/test_api_app.py,
> test_genanki_host.py, test_pyfsrs_host.py.

## 2. PWA first build

> In pwa/: `npm install && npm test && npm run build`. This code has never
> been built (written offline). Fix what surfaces — likely suspects, in
> order: sql.js wasm `?url` import in src/db.js, vite-plugin-pwa config in
> vite.config.js, version drift in package.json (ranges are educated
> guesses), React Testing Library setup in tests/setup.js. Do NOT redesign
> components; smallest change that builds.
> ACCEPT: vitest green, `npm run build` clean, `npm run preview` serves and
> the Library view renders in a browser.

## 3. Server boot + bundle delivery

> Fill .env from .env.example (see model-name comments — verify current
> names in your AI Studio / OpenRouter dashboards). `make compile-synth`,
> set BUNDLES_DIR=./out, then `make serve`. From another machine on the
> tailnet, GET /bundles and download the bundle. Optionally set
> SERVE_PWA_DIST=pwa/dist to serve the PWA from the same process.
> ACCEPT: synthetic bundle downloads over Tailscale; /docs (FastAPI swagger)
> loads.

## 4. Live Gemini analysis

> Run `python3 scripts/run_live_analysis.py`. It compiles the synthetic book
> with the real chain (Gemini → OpenRouter → Ollama) and runs both evals.
> Fix any payload-shape drift in src/parallel_reader/llm/gemini.py /
> openrouter.py (shapes were verified against docs 2026-06-10; drift should
> be minor). Report the liberty-recall number from analysis_eval.
> ACCEPT: analysis eval prints PASS with a non-mock source; note liberty
> recall in HANDOFF.md.

## 5. Real tokenizer + dictionary

> `pip install fugashi unidic && python -m unidic download && python3
> scripts/fetch_data.py --skip-unidic`. Run `pytest tests/host/
> test_fugashi_host.py -q`; extend _POS_MAP in
> src/parallel_reader/tokenize/fugashi_adapter.py for any UniDic POS that
> maps to "unknown" too often.
> ACCEPT: fugashi host tests green; then compile a real owned book pair:
> `python3 -m parallel_reader inspect-epub <jp.epub>` (triage), compile with
> `--tokenizer fugashi --embedder lexicon... wait, use --embedder labse after
> task 6`, and `python3 -m parallel_reader doctor <bundle>` reports OK.

## 6. LaBSE embedder

> `pip install sentence-transformers`, run `pytest tests/host/
> test_labse_host.py -q` (first run downloads ~1.8 GB). It compiles the
> synthetic book with --embedder labse and must beat the fixture embedder's
> thresholds (≥90% accuracy, all gaps).
> ACCEPT: test green; record the accuracy number in HANDOFF.md.

## 7. Phone QA

> Follow docs/qa-phone.md top to bottom on your phone over Tailscale.
> Fix only blocking issues; file cosmetic ones at the bottom of qa-phone.md.
> ACCEPT: every checkbox in qa-phone.md ticked.

## 8. WhisperX seam (Phase 4 begins)

> Implement WhisperXAligner._transcribe_words() in
> src/parallel_reader/audio/whisperx_aligner.py. The exact code is in the
> module docstring (API verified 2026-06-10); the rollup half is already
> implemented and tested. Append WhisperXAligner() to ALIGNERS in
> tests/audio/test_audio_contracts.py.
> ACCEPT: contract tests green with the real aligner on a short m4b/mp3;
> then recompile a real book with `--audio --en-audiobook <file> --aligner
> whisperx` and `python3 -m parallel_reader doctor <bundle>` is OK.

## 9. TTS seam

> Implement ONE engine in src/parallel_reader/audio/tts_engines.py
> (Style-Bert-VITS2 recommended first; per-engine TODO map is in the module
> docstring — model loading in __init__, chunking inside the engine).
> Append it to TTS_ENGINES in tests/audio/test_audio_contracts.py.
> ACCEPT: contract tests green; recompile with `--audio --tts-engine
> style-bert-vits2`; play a JP paragraph in the PWA with karaoke highlight.

## 10. Anki + sync round-out (Phase 5 close)

> With the server running: create cards from the reader on the phone, review
> a few, confirm /srs/sync from two devices (laptop browser + phone), then
> GET /srs/export.apkg and import into Anki — check note fields/templates.
> ACCEPT: same review state on both devices after sync; .apkg imports clean.
