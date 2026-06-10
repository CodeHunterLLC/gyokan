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

### pipeline stage5_audio (placeholder fn in runner.py)
- Status: STUB (returns 'skipped'); full AudioAligner/TTSEngine interfaces +
  contract tests land before final handoff (see audio/ section, Phase 4 scope)
- Why stubbed: GPU-only (WhisperX, TTS) — hard boundary

## Manual verification needed

- [ ] `cd pwa && npm install && npm test && npm run build` — FIRST host task;
      vitest component tests + clean build have never run (no npm egress here).
      Pure JS logic (romaji/script) is already verified via node parity tests.
- [ ] FastAPI app boot: `uvicorn parallel_reader.api.app:app` (fastapi was not
      installable here; services layer is fully tested, the HTTP shell is not)
- [ ] Phone testing of PWA over Tailscale (rendering, tap targets, OPFS
      persistence, airplane-mode offline reading) — see pwa/README.md
- [ ] Tailscale access to FastAPI server
- [ ] Live Gemini analysis run on synthetic + real book
- [ ] Live /ask against local Ollama Qwen3 32B
- [ ] Full UniDic install + real-book tokenization spot checks
- [ ] Full JMdict download + coverage check

