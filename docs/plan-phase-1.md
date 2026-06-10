# Plan — Phase 1: Compiler core

Goal (SPEC §9): EPUB parsing → tokenization → JMdict linking → alignment → SQLite
bundle, CLI only. Exit: compile the synthetic pair and the bundle's alignments look
right (verified mechanically against testdata ground truth + eval metrics).

Modules (src/parallel_reader/):
1. `bundle.py` — SQLite bundle: SPEC §5 schema + two bookkeeping tables
   (`pipeline_stage` for idempotent resume, `ruby_annotation` to carry Stage 1
   furigana ground truth to Stage 2). Manifest written at finalization.
2. `jmdict.py` — JMdict_e XML loader (works on mini snapshot AND real JMdict) +
   lemma/reading linker for tokenizers that don't carry jmdict ids natively.
3. `romaji.py` — deterministic kana→Hepburn converter (script toggles, SPEC §4 St.2).
4. `embed/` — Embedder protocol; `LexiconEmbedder` (gloss-word bag, hash-folded,
   L2-normalized — real cross-lingual signal without models); `labse.py` adapter
   (HOST-ONLY stub: sentence-transformers LaBSE).
5. `align.py` — monotonic DP aligner over embedding cosine; ops 1↔1, 2↔1, 1↔2,
   1↔0, 0↔1; per-pair confidence. The novel logic — heaviest tests.
6. `pipeline/` — stage0_intake, stage1_structure, stage2_tokenize, stage3_align,
   finalize (manifest+checksums); `runner.py` orchestrates, skips completed stages,
   each stage clears its own output before writing (idempotent + resumable).
7. `cli.py` — `python -m parallel_reader compile|inspect`.
8. `tests/` — per-module + idempotency/resume + end-to-end on synthetic book.
9. `evals/alignment_eval.py` — relation accuracy + confidence↔liberty correlation.

Stage 4 (LLM) and 5 (audio) are registered as stages but no-op in Phase 1.
