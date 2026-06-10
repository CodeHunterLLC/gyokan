# Decisions log (judgment calls not covered by SPEC)

- Repo lives in sandbox, mirrored to project folder + git bundle: mounted FS corrupts .git metadata.
- Python 3.10 compatibility target: sandbox has no 3.11; spec's 3.11+ re-verified on host.
- All network egress blocked in sandbox: stdlib-first implementation; pytest-style tests + minimal local runner; FastAPI app code isolated from testable services; npm build deferred to host.
- EPUB I/O via stdlib zipfile + lxml instead of ebooklib (spec lists ebooklib as "e.g."; sandbox can't install it; zipfile+lxml is dependency-free and sufficient).
- No real .env requested from owner: sandbox cannot reach any API, keys would be unusable; host fills .env from .env.example.
- Validation: hand-rolled schema validator (pure stdlib) instead of pydantic/jsonschema (uninstallable here); swap-friendly.
- Aligner scoring: per-paragraph-weighted ops + gated merge/split (combined embedding must beat both halves) — keeps drops/additions from being absorbed; constants documented in align.py.
- Modified Hepburn (ん always 'n', apostrophe before vowels/y); Kunrei stays an open item (SPEC §11).
- Chapters paired by index in Stage 1; count mismatches recorded in stage detail, not fatal.
- bundle.analysis keyed by alignment group_id (spec's alignment_id is ambiguous for N↔M groups; group covers all rows of one unit).
- PWA in JavaScript+JSDoc, not TS: no compiler available to validate TS; JSDoc keeps editor hints without build risk.
- sql.js (WASM) reads bundles fully client-side; bundles in OPFS — keeps reading 100% offline per SPEC §2/§6.
- Furigana 'rare' density = kanji outside a bundled common-kanji string (script.js); tune on host with real books.
- Stage 4 resumability = skip chapters whose groups all have analysis rows; QuotaError pauses the pipeline gracefully (stage 'failed: quota_exhausted', partial kept).
- Mock LLM (EchoAnalysisMock) parses the prompt's alignment map and emits schema-valid commentary — tests exercise prompt assembly, validation, repair and persistence without network.
- /ask context for paragraph scope resolves to the alignment GROUP (both languages + compile-time notes) — richer than the bare paragraph.
- Liberties badge in PWA: relation != 1to1 OR confidence < 0.45 (focus.js).
