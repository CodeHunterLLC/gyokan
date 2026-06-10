# STATUS

- Done: Step 0–2 (skeleton, env audit, synthetic harness), **Phase 1 — compiler core**:
  EPUB parse → tokenize → JMdict link → DP alignment → SQLite bundle; CLI
  (compile/inspect/dump-alignments); 30 tests green via scripts/runtests.py
- Alignment eval on synthetic book: 98.3% group accuracy, 4/4 drops+additions
  found, confidence correlates with planted liberties (0.62 clean vs 0.46 liberty)
- In progress: Phase 2 (PWA reader)
- Blocked/host-deferred: fugashi+UniDic, LaBSE, live LLM calls, npm builds (no egress)
