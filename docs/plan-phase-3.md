# Plan — Phase 3: LLM analysis

Goal (SPEC §9): Gemini compile pass (chapter-at-a-time, strict JSON, schema
validation, retry/repair, fallback chain, quota-resumable), paragraph focus
mode in the PWA, /ask with ask_cache. Live calls impossible here (no egress) —
everything runs against deterministic mocks; live verification is a HANDOFF item.

Modules:
1. `llm/` — LLMClient protocol (`generate(prompt, *, system, json_mode) -> str`),
   typed errors (QuotaError, TransportError, BadResponseError).
   `gemini.py` / `openrouter.py` / `ollama.py`: real REST clients (requests),
   WRITTEN-NOT-RUN. `chain.py`: ordered fallback honoring SPEC §4 Stage 4
   (Gemini → OpenRouter → local Qwen), records which model answered.
   `mock.py`: deterministic clients for tests (echo-from-prompt, flaky, quota).
2. `analysis/schema.py` — hand-rolled validator (no jsonschema in sandbox) with
   precise error strings (they feed the repair re-prompt). Spec'd fields:
   translation_notes, grammar_highlights (char-offset spans), nuance_flags,
   cut/added note for 1↔0 groups.
3. `pipeline/stage4_analysis.py` — per chapter: build prompt (both languages +
   alignment map), call chain, validate, retry/repair ×2, write analysis rows
   keyed by alignment group_id. RESUMABLE: chapters whose groups all have
   analysis rows are skipped; QuotaError pauses (stage failed/quota_exhausted,
   partial work kept) — rerun resumes.
4. `api/ask.py` — AskService: ask_cache lookup (sha256 of normalized question +
   scope) → on miss, context-stuffed prompt (paragraph pair + tokens) through a
   live chain (Ollama FIRST per SPEC §7, cloud fallback; Ollama
   unreachable-by-default here), cache write. app.py route wired.
5. PWA: long-press paragraph → FocusSheet (JP/EN side-by-side, commentary,
   liberties badge when confidence < 0.45 or gap relation); LookupSheet layer 2
   (grammar highlight covering the tapped token) + layer 3 (ask box, online).
6. Tests: schema validator, chain fallback/retry/repair, stage4 resume+quota,
   ask cache round-trip, prompt assembly; evals/analysis_eval.py for coverage.
