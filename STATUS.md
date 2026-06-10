# STATUS

- Done: Steps 0–2; Phases 1–3 complete; **Phases 4–5 scaffolded (session 2)**
  - Audio: stage5 orchestration REAL + tested (ffmpeg transcode, word→paragraph
    rollup, per-paragraph TTS layout, audio-pack API); GPU seams = 2 functions
  - PWA: audio player w/ karaoke + language toggle + speed; review deck UI;
    add-to-deck from lookup sheet; audio-pack OPFS download
  - SRS: **FSRS-4.5 fully implemented** (Py↔JS exact parity), /srs/sync server
    tested (LWW), Anki note builder tested, genanki export seam
- Verification: **93 sandbox tests green**; e2e demo passes both evals
- Session 3: **synthetic book generator engine** — LLM generation of new
  ground-truth book pairs (validated, repair loop, vocab-constraint mode,
  EPUB emission); build_synthetic refactored onto the shared engine; 100 tests
- Session 4 (credit savers): host-activating test suites (tests/host/ — API
  TestClient, fugashi, LaBSE, genanki, py-fsrs; skip-if-missing), host_checklist
  doctor, parser hardening + hostile EPUB fixtures, inspect-epub + bundle doctor
  CLIs, PWA settings/reading-position/theme/ask-preference, PWA-serving flag,
  CI workflow, Makefile, fetch_data.py — **110 tests green**
- Host-deferred: npm install/test/build + phone, live LLM, fugashi/UniDic, LaBSE,
  WhisperX/TTS seams, genanki, py-fsrs sanity (all mapped in HANDOFF.md)
