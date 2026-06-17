# Parallel Reader — Project Specification

**Status:** Draft v1 — design locked, pre-implementation
**Date:** 2026-06-10
**Audience:** Claude Code (implementation agent) and project owner
**Working title:** Parallel Reader (rename freely)

---

## 1. What This Is

A personal language-learning environment built around **parallel reading of books you own in two languages** (initially Japanese ⇄ English light novels). Instead of passive reading or drill apps, the tool mines the differences between an original text and its official translation to teach grammar, vocabulary, register, and translation nuance in context.

The owner is an intermediate-to-advanced Japanese learner (~6 years) with strong technical infrastructure (RTX 5090 / 32 GB VRAM, local Ollama, existing XTTS-based audiobook generation tool, free-tier cloud LLM keys) who learns best with high-stimulus, multi-modal input (text + audio + interaction simultaneously).

### Core experience

1. User ingests a book they own (JP EPUB + EN EPUB, optionally an EN audiobook m4b).
2. A one-time **compile step** produces a self-contained, portable **book bundle** with everything pre-computed.
3. The reader app presents the book with: tap-a-word dictionary lookup, paragraph-level JP⇄EN comparison with **translation commentary** (what the translator restructured, localized, dropped, softened — and why), karaoke-style audio sync in either language, configurable script display (kanji+furigana / kana / romaji), and one-tap card creation into a built-in SRS.

### Explicit non-goals (v1)

- Distributing or providing books. This is a **bring-your-own-files tool**. The owner uses books they own; what other users do with it is their own responsibility.
- Multi-user accounts, billing, or hosting other people's data.
- Beginner curriculum / lessons. This is a reading companion, not a course.
- Languages beyond JP⇄EN (but don't hard-code against it — keep language pair pluggable).

---

## 2. Guiding Principles

1. **Compile, don't live-infer.** All heavy AI work happens once at ingestion. Reading is database lookups — instant, offline-capable, free.
2. **Deterministic tools for deterministic problems.** Tokenization, readings, dictionary lookup, and script conversion come from morphological analyzers and dictionaries, never from an LLM. The LLM layer only does what only an LLM can do: explanation, comparison, nuance.
3. **The bundle is the product.** One SQLite file per book contains everything. Portable, syncable, offline, inspectable.
4. **Constrain v1 ruthlessly.** Reader + lookup + paragraph comparison + audio sync + SRS. Mini-games and gamification are v2+.
5. **Translator liberties are features.** Low-confidence alignments are the most interesting study moments — surface them, don't hide them.

---

## 3. System Architecture

```
┌─────────────────────────── Home Server (RTX 5090) ───────────────────────────┐
│                                                                               │
│  Ingestion Pipeline (Python, batch/CLI)                                       │
│   EPUB parse → tokenize (fugashi/UniDic) → align (LaBSE) →                    │
│   LLM analysis (Gemini 1M ctx, local Qwen3 32B fallback) →                    │
│   audio pass (WhisperX forced alignment / per-paragraph TTS) →                │
│   write book bundle (SQLite)                                                  │
│                                                                               │
│  API Server (FastAPI)                                                         │
│   /bundles      — list/download compiled book bundles                         │
│   /ingest       — trigger compilation of new uploads, report progress         │
│   /ask          — live inference: follow-up questions about a paragraph/token │
│   /srs/sync     — sync FSRS review state across devices                       │
│                                                                               │
│  Ollama (Qwen3 32B) ── local inference                                        │
└───────────────────────────────▲───────────────────────────────────────────────┘
                                │  Tailscale (no exposed ports)
                ┌───────────────┴────────────────┐
                │        React PWA (reader)       │
                │  service worker + OPFS = offline│
                │  desktop + mobile, one codebase │
                └─────────────────────────────────┘
```

### Key decisions (ADR-style, already accepted)

| # | Decision | Rationale | Rejected alternative |
|---|----------|-----------|----------------------|
| 1 | **Plain FastAPI**, not MCP, for app↔server | MCP is a protocol for LLM clients calling tools; an app wants a REST API. Owner's existing MCP server stays for his dev workflow only. | Reusing existing MCP server as app backend |
| 2 | **Tailscale** for remote access | Zero exposed ports, free, mobile clients, identity-based auth for free | Port forwarding + reverse proxy + auth layer |
| 3 | **PWA (React)**, not native apps | One codebase, epub.js ecosystem, service-worker offline | React Native / Swift+Kotlin |
| 4 | **SQLite book bundles** | Portability, trivial offline sync, compile-once model | Central Postgres serving live queries per tap |
| 5 | **Paragraph-level alignment** | Official translations restructure too heavily for reliable sentence alignment; sentence pairing happens *within* aligned paragraphs as best-effort | Sentence-level alignment as the contract |
| 6 | **FSRS scheduler in-app** + genanki `.apkg` export | Modern algorithm (better than SM-2), avoids Anki's UI, keeps Anki users happy via export | Anki as the only SRS (clunky UX) |
| 7 | **Gemini 1M-context for compile-time analysis**, local Qwen3 32B for live `/ask` | Whole chapters in one pass at compile time; free tier irrelevant once cached. Local model is fast/free/private for interactive follow-ups | Chunking everything through the 32B local model |
| 8 | **WhisperX** for EN m4b alignment; **per-paragraph TTS generation** for JP audio | Forced alignment of known text is cheap and accurate; generating TTS per-paragraph yields timestamps for free | LLM-based audio alignment; whole-book TTS then aligning it |

---

## 4. Ingestion Pipeline (the "Book Compiler")

CLI tool + `/ingest` endpoint. Stages are idempotent and resumable; each stage writes its output into the bundle so a failed run continues where it left off.

### Stage 0 — Intake
- Inputs: JP EPUB, EN EPUB, optional EN audiobook (m4b/mp3), optional metadata (title, series, volume).
- Validate: DRM-free, parseable, plausible language detection per file.

### Stage 1 — Structure extraction
- Parse both EPUBs (e.g. `ebooklib` + BeautifulSoup) into `chapters → paragraphs`, preserving order and chapter titles.
- **Preserve `<ruby>` furigana tags** from JP EPUBs — when present they're ground truth and override generated readings.
- Normalize whitespace/punctuation but keep original HTML snippet per paragraph for faithful rendering.

### Stage 2 — Tokenization & dictionary linking (deterministic, no LLM)
- `fugashi` + **UniDic** over every JP paragraph → per-token: surface form, lemma, reading (kana), part of speech, conjugation type/form, character offsets.
- Link tokens to **JMdict** entries (bundle a parsed JMdict snapshot; store `jmdict_id` per token where matched). Handle multi-token expressions via longest-match against JMdict.
- Derive display variants from token readings: kanji+furigana, kana-only, romaji (Hepburn). **Script toggles never require inference.**

### Stage 3 — Alignment
- Embed every paragraph in both languages with **LaBSE** (or comparable multilingual sentence-embedding model, runs locally).
- Align paragraphs with a monotonic dynamic-programming aligner (hunalign-style logic over embedding similarity) supporting 1↔1, 1↔2, 2↔1, and 1↔0 (dropped content) mappings.
- Store an **alignment confidence score** per pair. Low confidence is surfaced in the UI as "translator took liberties here" — a feature, not an error.

### Stage 4 — LLM analysis pass (compile-time, Gemini 1M context; chapter-at-a-time)
For each aligned paragraph pair, produce structured JSON:
- `translation_notes`: what was restructured, merged, localized, dropped, softened, or intensified, and the likely translator rationale (register, idiom, pacing, cultural reference).
- `grammar_highlights`: notable grammar points in the JP paragraph with token-offset spans, name of the pattern (e.g. 〜ばかりに, causative-passive, keigo register shift), and a 1–3 sentence in-context explanation.
- `nuance_flags`: formality/register notes, speaker-attitude markers, things that don't survive translation.
- For 1↔0 / 0↔1 alignments: a note on what was cut or added.

Implementation notes:
- Prompt with the **whole chapter** (both languages + alignment map) so commentary has narrative context; demand strict JSON out; validate against a schema; retry/repair on parse failure.
- Fallback chain: Gemini → OpenRouter free models → local Qwen3 32B with smaller windows. Record which model produced each note (`analysis_source`).
- Rate-limit aware: queue chapters, resume on quota exhaustion.

### Stage 5 — Audio pass
- **EN audiobook provided:** transcode to a streamable format, run **WhisperX** for word-level forced alignment against the known EN text, roll word timestamps up to paragraph spans → `audio_segments (lang=en, source=m4b, start_ms, end_ms)`.
- **JP audio (TTS):** generate **one clip per paragraph** via the owner's existing PyTorch TTS tool. Upgrade its backend from XTTS v2 (mediocre Japanese) to **Style-Bert-VITS2** or **GPT-SoVITS** (both strong for Japanese on this hardware; GPT-SoVITS supports voice cloning from a short sample for consistent series narration). Per-paragraph generation means timestamps are free.
- Same path works for EN TTS when no m4b exists.
- Store audio files alongside the bundle (bundle references relative paths); allow per-book "audio pack" download separate from the text bundle to keep offline sync light.

### Stage 6 — Bundle finalization
- Write manifest (book metadata, pipeline versions, models used, stage checksums) and integrity-check the bundle.

---

## 5. Data Model (per-book SQLite bundle)

```sql
book        (id, title_jp, title_en, series, volume, manifest_json)
chapter     (id, book_id, index, title_jp, title_en)
paragraph   (id, chapter_id, index, lang,            -- one row per language per paragraph
             text, html_original)
alignment   (id, jp_paragraph_id, en_paragraph_id,   -- supports 1↔N via multiple rows
             confidence, relation)                   -- relation: 1to1|merge|split|jp_only|en_only
analysis    (alignment_id, translation_notes_json,
             grammar_highlights_json, nuance_flags_json, analysis_source)
token       (id, paragraph_id, index, surface, lemma, reading_kana,
             pos, conj_type, conj_form, char_start, char_end, jmdict_id)
audio_segment (id, paragraph_id, lang, source,       -- source: m4b|tts
             file_ref, start_ms, end_ms, tts_voice)
ask_cache   (id, scope_type, scope_id, question_hash, question, answer,
             model, created_at)                      -- cached live-inference Q&A
```

Device-local (not in bundle): reading position, settings, and SRS state:

```sql
card        (id, book_id, token_ref, paragraph_ref,  -- sentence-in-context card
             front_config, fsrs_state_json, created_at)
review_log  (card_id, reviewed_at, rating, fsrs_snapshot_json)
```

SRS state syncs through `/srs/sync` (server holds the canonical copy; last-write-wins per card is acceptable for single-user v1).

---

## 6. Reader App (React PWA)

### Reading view
- epub-style paginated/scrolling reader rendering JP (default) with the user's script preference: **kanji+furigana / kana-only / romaji**, adjustable furigana density (all kanji / only rare kanji / none).
- **Tap a word** → bottom sheet, three escalating layers:
  1. *Instant (offline):* JMdict gloss, reading, lemma, POS, conjugation breakdown — straight from the bundle.
  2. *Cached insight (offline):* the compile-time grammar highlight covering this token, if any, with its span highlighted in the paragraph.
  3. *Ask (online):* free-form follow-up to `/ask` (local Qwen first, cloud fallback). Answers are written to `ask_cache` so repeat questions are offline next time.
- **Paragraph focus mode:** long-press a paragraph → side-by-side (or stacked, on mobile) JP/EN with the translation commentary, nuance flags, and grammar highlights. Low-confidence alignments get a visible "translator liberties" badge with the explanation of what diverged.
- **Add to deck** button on any token or full paragraph → creates an FSRS card using the actual sentence from the book as context.

### Audio
- Per-paragraph play controls; continuous play with **karaoke-style highlight** of the current paragraph (word-level highlight for WhisperX-aligned EN; paragraph-level for TTS JP unless the TTS engine emits finer timing).
- Language toggle mid-playback: switch between EN narration and JP TTS of the *same aligned paragraph*.
- Speed control (0.5×–2×).

### Review (built-in SRS)
- Daily queue driven by **FSRS**; card front configurable (JP sentence with target word blanked / word alone / EN→JP recall), back shows reading, gloss, the source paragraph, and a jump-back-to-book link.
- **Export to Anki:** one tap → `.apkg` via genanki (note type includes sentence, reading, gloss, source).

### Offline
- Service worker caches the app shell; bundles + optional audio packs stored in OPFS. Everything except `/ask` works offline. Reading position and reviews queue locally and sync when back on Tailscale.

### Settings
- Script display, furigana density, TTS voice, theme, model preference for `/ask` (local/cloud), bundle/audio storage management.

---

## 7. Model Strategy

| Task | Tool | Why |
|------|------|-----|
| Tokenization, readings, romaji, conjugation ID | fugashi + UniDic | Deterministic, instant, more accurate than LLMs |
| Dictionary lookup | JMdict (bundled snapshot) | Offline, authoritative |
| Paragraph alignment | LaBSE embeddings + DP aligner | Local, cheap, language-pair agnostic |
| Compile-time chapter analysis | **Gemini (1M ctx, free tier)** | Whole-chapter context in one pass |
| Compile-time fallback | OpenRouter free models → local Qwen3 32B | Quota resilience |
| Live `/ask` | **Qwen3 32B via Ollama** (strong at CJK), cloud fallback | Fast, free, private |
| EN audio alignment | WhisperX (large-v3) on 5090 | Word-level forced alignment |
| JP TTS | Style-Bert-VITS2 or GPT-SoVITS (upgrade owner's existing tool) | XTTS v2's Japanese is weak; these are the current strong local options |

Do **not** use Llama-family models for Japanese analysis; Qwen-family models substantially outperform them on CJK.

---

## 8. Testing Strategy — Synthetic Book Harness

Generate test books **JP-first**, then produce the "official EN translation" with an LLM instructed to take *deliberate, logged* liberties (merge two sentences here, localize this idiom, drop this aside, shift this register). The liberty log is ground truth.

Evals this enables:
- Alignment accuracy and whether **confidence scores correlate with actual divergence**.
- Whether translation commentary catches the planted liberties (precision/recall on the liberty log).
- Tokenization/furigana spot checks against the known source.
- End-to-end pipeline smoke test on a tiny 2-chapter synthetic book in CI.

---

## 9. Build Order (phased, each phase independently useful)

**Phase 1 — Compiler core:** EPUB parsing, tokenization, JMdict linking, alignment, bundle format. CLI only. *Exit: inspect a real book's bundle in a SQLite browser and the alignments look right.*

**Phase 2 — Minimal reader:** PWA shell, bundle loading, reading view with script toggles and layer-1 tap lookup. Tailscale + FastAPI bundle delivery. *Exit: read a real book on the phone with tap-to-define, offline.*

**Phase 3 — LLM analysis:** Gemini compile pass, paragraph focus mode with translation commentary and grammar highlights, `/ask` with caching. *Exit: long-press any paragraph and get useful commentary.*

**Phase 4 — Audio:** WhisperX alignment for the EN m4b, TTS upgrade + per-paragraph JP generation, karaoke playback, language toggle. *Exit: listen in either language with synced highlighting.*

**Phase 5 — SRS:** FSRS queue, card creation from reader, review UI, Anki export, cross-device sync. *Exit: daily reviews sourced from actual reading.*

**Phase 6 (v2+, parked):** mini-games on grammar/vocab, stats dashboards, more language pairs, multi-user hardening, EPUB annotation export.

---

## 10. Implementation Model Routing

This project is built in Claude Code. Different phases warrant different models — the goal is high confidence without burning quota on routine work.

| Phase | Recommended model | Why |
|-------|-------------------|-----|
| 1 — Compiler core | **Opus 4.8** | Mostly library wiring (ebooklib, fugashi, JMdict), but the Stage 3 alignment DP algorithm is the most novel logic in the project — keep Opus for it |
| 2 — Minimal reader | **Sonnet 4.6** | PWA shell, epub-style rendering, tap lookup — routine frontend with established patterns |
| 3 — LLM analysis | **Opus 4.8** | Prompt design for the Gemini analysis pass + structured-output validation is the craft-heavy part; escalate to **Fable 5** only if commentary quality or JSON reliability stalls after a few iterations |
| 4 — Audio | **Opus 4.8** | WhisperX/CUDA integration and the TTS module extraction can get gnarly; drop back to Sonnet once the pipelines run |
| 5 — SRS | **Sonnet 4.6** | FSRS has reference implementations; review UI and genanki export are routine |
| 6 — v2+ features | Sonnet 4.6 by default | Escalate per-feature only if something proves genuinely hard |

**Standing instruction to the implementing agent:** at the end of each phase, after the exit criterion is met, explicitly announce: *"Phase X complete. Recommend switching to [model] for Phase Y, because [one-line reason from the table above]."* If the current phase repeatedly fails on the same problem (3+ attempts), recommend escalating one tier (Sonnet → Opus → Fable 5) for that problem only, then returning to the phase default.

---

## 11. Open Items (decide during implementation, low-stakes)

- Exact bundle/audio-pack sync UX (auto-sync on Tailscale vs. explicit download).
- Whether `ask_cache` ships back into the bundle so insights accumulate per book.
- Romaji scheme toggle (Hepburn default; Kunrei as an option?).
- TTS voice selection UX (per-book voice? per-character is out of scope for v1).
- Synthetic-book generator prompt design (lives in the test harness, iterate freely).
