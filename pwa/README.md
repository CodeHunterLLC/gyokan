# Parallel Reader PWA

React + Vite + vite-plugin-pwa. Reads SQLite book bundles entirely client-side
(sql.js WASM); bundles are stored in OPFS for offline reading. See docs/SPEC.md §6.

## ⚠ Build status

Written in a sandbox with **no npm registry access** — `npm install` /
`npm run build` / `npm test` (vitest) have never executed. **First host task:**

```bash
cd pwa
npm install
npm test          # vitest: script logic + Paragraph/LookupSheet component tests
npm run build     # must produce dist/ clean
npm run dev       # then open on phone via Tailscale, VITE_API_BASE=http://<ts-ip>:8500
```

Likely first-run issues to check: sql.js wasm asset path (`?url` import in
src/db.js), vite-plugin-pwa version drift, React 18 peer warnings. The pure
logic (romaji.js, script.js) IS verified — tests/test_js_logic.py drives it
through node against the python implementations.

## Manual phone verification (HANDOFF item)

1. `uvicorn parallel_reader.api.app:app --host 0.0.0.0 --port 8500` with
   BUNDLES_DIR pointing at compiled bundles.
2. Open the PWA from the phone (Tailscale IP), download the synthetic bundle,
   toggle airplane mode, confirm: reading works, script toggles work, tap-lookup
   works, app relaunches offline (service worker + OPFS).
