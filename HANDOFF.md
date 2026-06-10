# HANDOFF.md — contract for finishing on the host machine

Target: Copilot + Opus 4.8 on the owner's machine (RTX 5090, Ollama, Tailscale).
Scope done here: Phases 1–3 (compiler core, minimal reader, LLM analysis), with stubs
where the dev sandbox couldn't run things. Phases 4–5 are yours.

## Environment used for this session (and its limitations)

- Linux sandbox, **Python 3.10.12** (spec says 3.11+; all code kept 3.10-compatible —
  no `tomllib`-only paths, no 3.11 syntax). Re-verify on host with 3.11+.
- Node v22, npm 10.9.8 — fine.
- **The Windows-mounted project folder cannot host a live `.git`** (FUSE rename/lock
  corruption). The real repo was kept in the sandbox and exported to `repo.git.bundle`
  in this folder. On the host: `git clone repo.git.bundle parallel-reader` (or
  `git init && git pull repo.git.bundle main`) to recover full history.
- No GPU, no Ollama, no Tailscale, no large model downloads (LaBSE ~1.8 GB, UniDic
  ~1 GB, WhisperX, TTS all out). Everything behind interfaces + stubs (see registry).
- Network egress allowlisted; PyPI/npm work, arbitrary downloads may not.

## Stub registry

(populated as stubs are created — every stub gets an entry)

## Manual verification needed

- [ ] Phone testing of PWA (rendering, tap targets, OPFS persistence)
- [ ] Tailscale access to FastAPI server
- [ ] Live Gemini analysis run on synthetic + real book
- [ ] Live /ask against local Ollama Qwen3 32B
- [ ] Full UniDic install + real-book tokenization spot checks
- [ ] Full JMdict download + coverage check

