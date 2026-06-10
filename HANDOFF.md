# HANDOFF.md — contract for finishing on the host machine

Target: Copilot + Opus 4.8 on the owner's machine (RTX 5090, Ollama, Tailscale).
Scope done here: Phases 1–3 (compiler core, minimal reader, LLM analysis), with stubs
where the dev sandbox couldn't run things. Phases 4–5 are yours.

## Environment used for this session (and its limitations)

- Linux sandbox, **Python 3.10.12** (spec says 3.11+; all code kept 3.10-compatible —
  no 3.11-only syntax). Re-verify on host with 3.11+.
- Node v22, npm 10.9.8 present, **but ALL network egress is blocked** (PyPI, npm
  registry, GitHub, CDNs, Gemini/OpenRouter APIs all 403/unreachable). Consequences:
  - **No pip installs.** Available preinstalled: bs4, lxml, numpy, requests, PyYAML,
    Jinja2. NOT available: pytest, fastapi, pydantic, uvicorn, ebooklib, fugashi.
  - Tests are written as **standard pytest tests** but run here via
    `scripts/runtests.py` (a minimal pytest-compatible runner). On the host, install
    pytest and run `pytest` directly — no test changes needed.
  - **`npm install` / `npm run build` could not be executed.** The PWA source,
    package.json, and vitest tests are complete but unverified — first host task.
  - **Live LLM calls impossible here** even with keys, so `.env` was intentionally
    left for the host (no point pasting secrets into an offline sandbox). Copy
    `.env.example` → `.env` on the host and fill keys.
- **The Windows-mounted project folder cannot host a live `.git`** (FUSE rename/lock
  corruption). The real repo was kept in the sandbox and exported to `repo.git.bundle`
  in this folder. On the host: `git clone repo.git.bundle parallel-reader` to recover
  full history.
- No GPU, no Ollama, no Tailscale, no large model downloads (LaBSE, UniDic, WhisperX,
  TTS). Everything behind interfaces + stubs (see registry).

## Stub registry

### tokenize.fugashi_adapter.FugashiTokenizer
- Status: WRITTEN-NOT-RUN (fugashi + UniDic uninstallable in sandbox)
- Why stubbed: UniDic is a ~1 GB download; no PyPI access either
- Interface contract: Tokenizer protocol (tokenize/base.py) — tokens tile the
  text, simplified POS tags per docs/pos-tags.md, readings in hiragana
- Tests the real impl must pass: tests/test_synthetic_fixture.py token-shape
  assertions generalize; on host run `pytest tests/` plus spot-check a real
  paragraph: surfaces concatenate to input, offsets correct, readings kana
- Suggested first prompt for the next agent: "Install fugashi + unidic, run
  pytest, then tokenize 青空文庫の一段落 with FugashiTokenizer and verify
  offsets/readings; fix _POS_MAP gaps that surface."

### embed.labse.LaBSEEmbedder
- Status: WRITTEN-NOT-RUN (model ~1.8 GB; no downloads in sandbox)
- Why stubbed: hard boundary — no large model downloads
- Interface contract: embed(texts, lang) -> (n, dim) float32, L2-normalized rows
- Tests the real impl must pass: tests/test_align.py invariants + evals/
  alignment_eval.py on the synthetic bundle must PASS (>=85% acc, all gaps,
  confidence correlation) when compiled with --embedder labse
- Suggested first prompt: "pip install sentence-transformers; recompile the
  synthetic book with --embedder labse; run evals/alignment_eval.py and compare
  to the lexicon embedder's 98.3%."

### llm.gemini.GeminiClient / llm.openrouter.OpenRouterClient
- Status: WRITTEN-NOT-RUN (zero egress in sandbox)
- Why stubbed: no network; even keys would be unusable here
- Interface contract: LLMClient (llm/base.py) — generate(prompt, system,
  json_mode) -> str; raise QuotaError on 429, TransportError on network/5xx,
  BadResponseError otherwise. Chain + stage4 behavior is fully tested via mocks.
- Tests the real impls must pass: tests/test_llm_chain.py semantics; then
  scripts/run_live_analysis.py end-to-end (synthetic book, real Gemini)
- Suggested first prompt for the next agent: "Fill .env, run
  scripts/run_live_analysis.py, fix any Gemini/OpenRouter payload-shape drift,
  and report the liberty-recall number from analysis_eval."

### llm.ollama.OllamaClient + /ask live path
- Status: WRITTEN-NOT-RUN; unreachable-by-default here by design (kickoff)
- Interface contract: same LLMClient; /ask chain is LOCAL-FIRST (SPEC §7) —
  build_ask_chain() = [ollama, gemini?, openrouter?]
- Tests: tests/test_ask_service.py (mocked, incl. ollama-down fallback);
  live: start Ollama with qwen3:32b, POST /ask, verify ask_cache row + repeat
  question returns cached=true
- Suggested first prompt: "With Ollama running locally, uvicorn the API, hit
  /ask for a token and a paragraph scope, verify cache hits offline."

### audio: Phase 4 is now SCAFFOLDED, not just stubbed (session 2)
stage5_audio is a REAL, tested orchestration: transcode (real ffmpeg, tested) →
align → audio_segment rows incl. words_json karaoke timings; per-paragraph TTS
with file reuse on rerun. It runs end-to-end against the stubs today
(tests/audio/test_stage5_audio.py). Only two seams need the GPU:

#### audio.whisperx_aligner.WhisperXAligner._transcribe_words()
- Status: NotImplementedError seam; ROLLUP HALF IS DONE+TESTED (audio/rollup.py
  — greedy monotonic word→paragraph matching, ASR-junk skip budget,
  interpolation for unmatched paragraphs)
- Copilot TODO: ~15 lines, written out verbatim in the module docstring
- Tests: tests/audio/test_audio_contracts.py (append to ALIGNERS) +
  tests/audio/test_rollup.py already covers the hard logic

#### audio.tts_engines.StyleBertVits2Engine / GptSovitsEngine.synthesize()
- Status: NotImplementedError seams; constructor/contract + per-engine TODO
  maps in the module docstring (incl. voice-cloning notes for GPT-SoVITS and
  long-paragraph chunking responsibility)
- Tests: tests/audio/test_audio_contracts.py (append to TTS_ENGINES)
- After either works: recompile with --audio --tts-engine <name> and the whole
  pipeline + PWA player light up unchanged

### srs: Phase 5 is IMPLEMENTED except two host items
- **FSRS-4.5 is COMPLETE** (python srs/fsrs.py ↔ js pwa/src/srs/fsrs.js, exact
  parity over a 324-case grid). HOST CHECKBOX: `pip install fsrs` and sanity-
  compare a few transitions against py-fsrs; if their defaults drifted, update
  WEIGHTS in BOTH files (parity test will hold you honest).
- /srs/sync server store: DONE + tested (LWW per card, idempotent logs).
- Device store (pwa/src/srs/store.js, sql.js+OPFS), ReviewView, AudioBar:
  written-not-run — same npm/vitest host pass as the rest of the PWA.

#### srs.anki_export.export_apkg()
- Status: WRITTEN-NOT-RUN (genanki not installable here); build_notes() is
  framework-free and TESTED
- Tests: import an exported .apkg into Anki once, eyeball the note type
- Suggested prompt: "pip install genanki, hit /srs/export.apkg after a few
  reviews, import into Anki and check fields/templates."

### pipeline stage5_audio — no longer a stub
- cfg.audio=False by default; `--audio` (CLI) or audio=True enables it

## Manual verification needed

- [ ] `cd pwa && npm install && npm test && npm run build` — FIRST host task;
      vitest component tests + clean build have never run (no npm egress here).
      Pure JS logic (romaji/script) is already verified via node parity tests.
- [ ] FastAPI app boot: `uvicorn parallel_reader.api.app:app` (fastapi was not
      installable here; services layer is fully tested, the HTTP shell is not)
- [ ] Phone testing of PWA over Tailscale (rendering, tap targets, OPFS
      persistence, airplane-mode offline reading) — see pwa/README.md
- [ ] Tailscale access to FastAPI server
- [ ] Live Gemini analysis run: `python3 scripts/run_live_analysis.py` —
      report liberty recall (evals/analysis_eval.py) on synthetic, then a real book
- [ ] Live /ask against local Ollama Qwen3 32B
- [ ] Full UniDic install + real-book tokenization spot checks
- [ ] Full JMdict download + coverage check


### synthbook.generate_book() — live generation (engine is DONE, tested)
- Status: machinery complete (prompt design per SPEC §11, schema validation,
  repair loop, vocabulary-constraint mode, artifact derivation shared with the
  hand-written fixture); only LIVE generation needs an LLM
- Entry point: `python3 scripts/generate_synthetic_book.py --theme "..."
  --out testdata/generated/<name>` (add --constrain-to-lexicon to keep the
  FixtureTokenizer/ruby path working; otherwise tokenize with fugashi)
- Tests: tests/test_synthbook.py (incl. full pipeline compile of a generated
  book); live checkbox = generate one book, eyeball the JP, run the evals
  against its liberty_log.json

## Recommended host-machine order (Copilot + Opus 4.8)

**docs/copilot-prompts.md contains a ready-to-paste prompt per task below,
each with an explicit acceptance criterion. docs/qa-phone.md is the phone
test script.** API shapes in llm/gemini.py, llm/openrouter.py and the
WhisperX seam docstring were verified against live docs on 2026-06-10;
py-fsrs is now FSRS-6 while ours is FSRS-4.5 by design (see
tests/host/test_pyfsrs_host.py docstring).

**Start with `python3 scripts/host_checklist.py`** — it walks everything below,
prints exactly what's missing and the next command, and is safe to re-run until
all green. The numbered list is the same content for human reading:

1. `git clone repo.git.bundle parallel-reader && cd parallel-reader`
2. Python 3.11+ venv; `pip install pytest ebooklib? (not needed) fastapi
   'uvicorn[standard]' requests python-dotenv` → `pytest` (62 tests must pass as-is)
3. `cd pwa && npm install && npm test && npm run build` (first real build ever)
4. Fill `.env`; `python3 scripts/run_live_analysis.py` → report liberty recall
5. `pip install fugashi unidic && python -m unidic download` → real-book compile
6. `pip install sentence-transformers` → recompile `--embedder labse`, re-run
   `evals/alignment_eval.py`
7. Phone test over Tailscale (pwa/README.md) — incl. review deck + sync
8. Phase 4 GPU seams: whisperx_aligner.py + tts_engines.py docstrings are the
   exact TODO maps; contract tests are waiting
9. deploy/ has the systemd unit + step list for making it permanent
10. `python3 scripts/fetch_data.py` downloads JMdict + installs UniDic;
    `make help` lists all common commands; .github/workflows/ci.yml runs the
    whole gauntlet if the repo gets a GitHub remote
11. Real-book intake: `python3 -m parallel_reader inspect-epub <file>` to
    triage, compile, then `python3 -m parallel_reader doctor <bundle>` to
    verify integrity. The parser is hardened against EPUB2/NCX, div-paragraph
    books, rp-ruby and undefined entities (testdata/hostile/) — if a real book
    still breaks Stage 1, add it as a hostile fixture first, then fix.

## Exact first prompt for the next agent

> You are continuing the Parallel Reader project (read CLAUDE.md, then
> docs/SPEC.md, then HANDOFF.md in full). Phases 1–3 are implemented and tested
> in an offline sandbox; your machine has GPU, network, and the real toolchain.
> Work through "Recommended host-machine order" in HANDOFF.md steps 1–7,
> fixing anything that only surfaces with real dependencies (npm build, FastAPI
> boot, live Gemini payload shapes, fugashi POS mapping, LaBSE alignment eval).
> Do not change architecture decisions (SPEC §3). When steps 1–7 are green,
> start Phase 4 (audio) by implementing WhisperXAligner against
> tests/audio/test_audio_contracts.py.
