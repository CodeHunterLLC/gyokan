# Reader view options — build & QA checklist

Adds: display **granularity** (sentence / paragraph / page) orthogonal to the
existing layout (side-by-side / stacked / JP-only / EN-only); a header
**flag/flip** button; **per-sentence TTS** routed by language; **tap-word-again
to speak it**; and a **sentence-pairing confidence** indicator. All view choices
persist in localStorage (`pr-reader-*`).

Authored in the Cowork sandbox via bash on the mount (FUSE-coherent). Pure logic
is node-tested (`tests/test_js_reader_views.py`, 5 tests; full `test_js` group =
17 green). The React/DOM/TTS pieces are JSX-parse-checked only — **build + QA on
the host.**

## New / changed files
- `pwa/src/viewPrefs.js` — persisted layout/granularity/flipped/scriptMode/density
- `pwa/src/reader/sentences.js` — JP/EN sentence split + best-effort pairing + confidence
- `pwa/src/reader/pagination.js` — greedy page packer (pure)
- `pwa/src/reader/Pager.jsx` — e-reader pagination (measures heights, reflows on resize)
- `pwa/src/alignedBlocks.js` — `readingUnitsForChapter`, `unitJpText`, `unitEnText`
- `pwa/src/audio/playSpeech.js` — `speakSentencesViaEdge` sequencer; word speak via `speakViaEdge`
- `pwa/src/reader/{ReaderView,ParagraphChunk,Paragraph,EnParagraph,ReaderMenu}.jsx`
- `pwa/src/styles.css` — selected word, confidence badge, flag/flip, pager

## Build
```
cd pwa && npm test && npm run build
```

## Manual QA (phone + desktop)
- [ ] Menu → "Show as": Sentence / Paragraph / Page all render; choice persists across reload
- [ ] Side-by-side & Stacked both honor the chosen granularity
- [ ] Header button: in JP-only/EN-only it's a flag → tap swaps language; in
      side-by-side/stacked it's ⇅ → tap flips which language is first
- [ ] Flip is visual only: after flipping, double-tapping the **Japanese** side
      still plays Japanese and the **English** side still plays English
- [ ] Sentence mode shows a confidence dot on uneven/reordered pairs; hovering
      (title tooltip) suggests Paragraph/Page view
- [ ] Tap a word → lookup opens + word highlights; tap the **same** word again →
      it speaks just that word (correct language)
- [ ] Audio plays one sentence at a time (watch the /tts calls); stopping works
- [ ] Page mode: page N / M shows, ‹ / › and the jump box work; resizing the
      window re-paginates; page position is remembered per chapter
- [ ] All choices still set after closing and reopening the app

## Notes / tunables
- Sentence boundaries are conservative (won't split inside quotes; ellipsis is
  never a boundary). Tune `JP_CONT` / boundary rules in `sentences.js`.
- Page height allowance: `CONTROLS_ALLOWANCE` and `UNIT_GAP` in `Pager.jsx`.
- Confidence thresholds: `confidenceLevel()` in `sentences.js`.
- Bundled (compile-time) audio clips are per-paragraph; in Sentence mode a
  double-tap that resolves to a bundled clip plays the whole paragraph (only
  when "prefer offline" is on and a clip exists). The default Edge path is
  per-sentence.

## Playwright e2e + visual screenshots (host)

A self-contained harness (`pwa/test/harness.html`) mounts the real `ReaderView`
with an in-memory fake bundle — no backend or compiled `.sqlite` needed. The
suite drives the new flows and writes screenshots Claude can read back.

```bash
cd pwa
npm install              # pulls @playwright/test (added to devDependencies)
npm run e2e:install      # one-time: downloads the Chromium browser
npm run e2e              # runs headless; writes screenshots + HTML report
npm run e2e:report       # opens the HTML report
```

Outputs:
- `pwa/e2e/__screens__/01-paragraph.png … 07-single-en.png` — flow screenshots
- `pwa/playwright-report/` — full HTML report (traces on failure)

What it asserts:
- granularity: Paragraph = 2 cards, Sentence = 4 cards, Page shows pager controls
- word tap opens a **non-modal** lookup (asserts `.sheet-backdrop` count = 0 — no
  page dim) and a second tap fires `POST /tts` with that word + the JP voice
- an English word fires `/tts` with an English voice (language routing)
- flip swaps the JP/EN column order **and** JP words still speak Japanese after
  the flip (TTS follows language, never screen position)
- single-language flag swaps JP↔EN

After you run it, the PNGs live in `pwa/e2e/__screens__/`. Claude can open those
files directly and post them in chat for visual review — so you don't have to
eyeball every state yourself.

Note: this can only run on the host (the Cowork sandbox has no browser and no
network to install one). Claude authored + parse-checked it but did not execute it.

## Full-app e2e (mocked backend) — `pwa/e2e/app.spec.js`

Beyond the reader harness, this drives the **real `App`** (real sql.js + OPFS in
the browser) with the entire backend mocked via Playwright `route`, and a
**committed fixture bundle** (`pwa/e2e/fixtures/synthetic.sqlite`, generated from
the synthetic book) served for `/bundles/synthetic`.

Covered flows (each saves an `app-0N-*.png` screenshot):
1. Library lists the server catalog
2. Download a bundle → it moves to "On this device" → open it → the real reader
   renders from the real SQLite bundle → switch granularity (more cards)
3. Settings view opens
4. Review deck opens
5. Add / ingest view opens

Mocked endpoints: `/bundles`, `/bundles/:id` (fixture), `/bundles/:id/audio`
(404), `/tts`, `/srs/sync`, `/ask`, `/voices/edge`, `/voices/offline`,
`/ingest/upload`, `/ingest/:job`.

Run: `cd pwa && npm run e2e` (both specs). Screenshots land in
`pwa/e2e/__screens__/`.

Not yet covered (host/auth work): real backend integration, authentication,
audio playback against real clips, and live LLM `/ask`. These are the natural
first items for the auth/testing handoff.
