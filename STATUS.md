# STATUS

- Done: Steps 0–2; **Phases 1–3 complete** (full sandbox scope)
  - Compiler: EPUB→tokens→JMdict→DP alignment→SQLite bundle; idempotent/resumable
  - Reader PWA: offline bundles (OPFS+sql.js), script toggles, layered tap lookup,
    paragraph focus mode with commentary + liberties badge, ask box
  - Analysis: chapter-at-a-time prompt, strict-JSON schema validation w/ repair,
    Gemini→OpenRouter→Ollama fallback chain, quota-resumable; /ask with ask_cache
- Verification: 62 sandbox tests green; synthetic e2e: alignment 98.3%, 4/4
  drops/additions, confidence↔liberty correlation YES, analysis 60/60 schema-valid
- Host-deferred (HANDOFF.md): npm install/test/build + phone test, live LLM runs,
  fugashi/UniDic, LaBSE, FastAPI boot, Phase 4 audio (interfaces+contract tests ready)
