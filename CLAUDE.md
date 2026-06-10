# Parallel Reader

Personal JP⇄EN language-learning app: compile owned book pairs (JP+EN EPUBs) into
self-contained SQLite bundles with tokenization, dictionary links, paragraph alignment,
and LLM translation commentary; read them in an offline-capable React PWA with
tap-to-define, script toggles, audio sync (later), and built-in SRS (later).
Heavy AI runs once at compile time; reading is pure DB lookups.

**Read docs/SPEC.md before any work.** Architecture decisions in SPEC §3 are final.

**Current phase:** Phase 1 complete → starting Phase 2 (minimal PWA reader)

See HANDOFF.md for environment limitations, stubs, and host-machine work items.
