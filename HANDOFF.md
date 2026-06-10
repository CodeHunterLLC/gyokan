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

(populated as stubs are created — every stub gets an entry)

## Manual verification needed

- [ ] Phone testing of PWA (rendering, tap targets, OPFS persistence)
- [ ] Tailscale access to FastAPI server
- [ ] Live Gemini analysis run on synthetic + real book
- [ ] Live /ask against local Ollama Qwen3 32B
- [ ] Full UniDic install + real-book tokenization spot checks
- [ ] Full JMdict download + coverage check

