# Plan — Phase 2: Minimal reader

Goal (SPEC §9): PWA shell, bundle loading, reading view with script toggles +
layer-1 tap lookup; FastAPI bundle delivery. Exit criterion (read on phone over
Tailscale) is HOST-ONLY — sandbox delivers code + tests + manual steps.

Architecture:
- PWA (pwa/): React 18 + Vite + vite-plugin-pwa, **JavaScript + JSDoc** (no TS
  compiler risk in an environment that can't run one). sql.js (WASM SQLite)
  opens bundles entirely client-side; bundles live in OPFS for offline.
  Reader renders from token rows: kanji+furigana (<ruby>), kana-only, romaji
  (JS port of the Hepburn converter), furigana density all/rare/none
  ("rare" = contains kanji outside a bundled common-kanji set).
  Tap a token → bottom sheet with JMdict gloss/reading/POS/conjugation (layer 1,
  fully offline from the bundle; layers 2–3 arrive in Phase 3).
- Server (src/parallel_reader/api/): FastAPI app (app.py) is a thin shell over
  framework-free services.py (list/serve bundles, ingest jobs) — services are
  fully tested in-sandbox; app.py itself + uvicorn run is a host verification item.
- Tests: services (sandbox), JS logic mirrored in tests/test_js_logic.py via
  node (romaji port ↔ python parity), vitest component tests (HOST: npm test).
