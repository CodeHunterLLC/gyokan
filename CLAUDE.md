# Parallel Reader

Personal JP⇄EN language-learning app: compile owned book pairs (JP+EN EPUBs) into
self-contained SQLite bundles with tokenization, dictionary links, paragraph alignment,
and LLM translation commentary; read them in an offline-capable React PWA with
tap-to-define, script toggles, audio sync (later), and built-in SRS (later).
Heavy AI runs once at compile time; reading is pure DB lookups.

**Read docs/SPEC.md before any work.** Architecture decisions in SPEC §3 are final.

**Current phase:** Phases 1–5 complete on host (2026-06-15). Interactive smoke:
`python scripts/run_micro_demo.py --serve`. See STATUS.md.

See HANDOFF.md for environment limitations, stubs, and host-machine work items.

## Commits and PRs (owner rule, 2026-12-17)
- No `Co-Authored-By: Claude` trailer and no "Generated with Claude Code" line in commits or PRs.
- No `claude/` branch prefix.
- Commit as `hunter13118 <38093878+hunter13118@users.noreply.github.com>`.
