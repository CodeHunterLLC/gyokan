# Parallel Reader

Personal JP⇄EN language-learning environment: compile owned book pairs
(JP+EN EPUBs, optional EN audiobook) into self-contained SQLite bundles —
tokenization, JMdict links, paragraph alignment, LLM translation commentary,
audio sync — and read them in an offline React PWA with tap-to-define, script
toggles, karaoke audio, and built-in FSRS reviews. Heavy AI runs once at
compile time; reading is pure DB lookups.

| Where to look | What |
|---|---|
| `docs/SPEC.md` | Authoritative spec — §3 decisions are final |
| `HANDOFF.md` | State of the build + remaining host work |
| `docs/copilot-prompts.md` | Paste-ready prompt per remaining task |
| `STATUS.md` | At-a-glance progress |
| `make help` | All common commands |

## Quick start (host machine)

```bash
git clone repo.git.bundle parallel-reader && cd parallel-reader
python3 scripts/host_checklist.py   # tells you everything else
```

## Layout

```
src/parallel_reader/   compiler pipeline, API server, LLM clients, FSRS, audio
pwa/                   React PWA (reader, review deck, audio player)
testdata/synthetic/    ground-truth test book (+ generator: scripts/generate_synthetic_book.py)
testdata/hostile/      real-world-messy EPUB fixtures
tests/                 110 sandbox tests; tests/host/ auto-activate with deps
evals/                 alignment + analysis evals against the liberty log
deploy/                systemd unit + server setup
```

Built in an offline Cowork sandbox (Phases 1–3 complete, 4–5 scaffolded);
git history lives in `repo.git.bundle` because the project folder can't host
a live `.git` (see HANDOFF.md).
