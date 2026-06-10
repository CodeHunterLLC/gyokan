# STATUS

- Done: Step 0–2 (skeleton, env audit, synthetic harness), **Phase 1 — compiler core**:
  EPUB parse → tokenize → JMdict link → DP alignment → SQLite bundle; CLI
  (compile/inspect/dump-alignments); 30 tests green via scripts/runtests.py
- Alignment eval on synthetic book: 98.3% group accuracy, 4/4 drops+additions
  found, confidence correlates with planted liberties (0.62 clean vs 0.46 liberty)
- Done: **Phase 2 — minimal reader**: React PWA (library/OPFS/sql.js, reading view,
  script toggles incl. furigana density, layer-1 tap lookup) + FastAPI bundle
  delivery (tested service layer); JS logic verified via node parity tests
- In progress: Phase 3 (LLM analysis)
- Blocked/host-deferred: fugashi+UniDic, LaBSE, live LLM calls, npm builds (no egress)
