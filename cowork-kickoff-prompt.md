# COWORK KICKOFF — Parallel Reader Build

You are building **Parallel Reader**, a personal language-learning application, inside this directory. You have full autonomy to plan, scaffold, implement, test, and iterate. Work through as much as possible without stopping; only pause when you hit a hard blocker listed in "When to stop and ask."

---

## Step 0 — Orient (do this first, before any code)

1. Confirm the file `parallel-reader-spec.md` exists in this directory. **It is the authoritative project specification — read it in full before anything else.** If it is missing, STOP and ask me for it.
2. Create the project skeleton:
   - `docs/SPEC.md` — move/copy the spec here
   - `CLAUDE.md` at repo root containing: a 5-line project summary, "Read docs/SPEC.md before any work," the current phase, and a pointer to `HANDOFF.md`
   - `HANDOFF.md` — see "Handoff discipline" below
   - `git init`, sensible `.gitignore` (Python, Node, `.env`, `*.sqlite`, audio files, model files)
3. Verify your environment: confirm you can run Python 3.11+, create a venv, `pip install`, run Node/npm, and run `pytest`. Record what works and any limitations at the top of `HANDOFF.md`.

## Step 1 — Secrets and inputs

- Create `.env.example` with every variable the project will need (`GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `OLLAMA_BASE_URL`, etc.). **Never hardcode keys. Never write a real `.env` yourself** — ask me once, early, to fill in `.env`, then continue working on things that don't need it while you wait.
- Do not assume test books exist. You will create your own (next step).

## Step 2 — Build the synthetic book harness FIRST (Spec §8)

Before the real pipeline, build the synthetic test-book generator:

- Generate a small Japanese-first "light novel" (2 chapters, ~30 paragraphs each) and a deliberately-liberty-taking English "translation," with a machine-readable **liberty log** (every merge, split, drop, localization, register shift — with paragraph indices).
- If `GEMINI_API_KEY` isn't available yet, hand-write a small fixture pair yourself with a liberty log — quality matters less than having ground truth.
- Package both as valid EPUBs (this also forces you to build/verify EPUB writing early).
- Output to `testdata/`. This is the fixture for all pipeline tests.

## Step 3 — Execute Phases 1 → 3 from the spec (§9), in order

You are responsible for **Phases 1, 2, and 3 only**. Phase 4 (audio) and live-service integration are explicitly OUT of your scope (see boundaries below) — stub them.

For each phase:
- Implement per the spec. Follow the architecture decisions in §3 exactly — do not relitigate them. If you believe a decision is wrong, note your objection in `HANDOFF.md` and implement it as specified anyway.
- Write pytest tests as you go; the synthetic book is your fixture. Pipeline stages (Spec §4) must be idempotent and resumable — test that specifically.
- Meet the phase exit criterion, demonstrate it (e.g., a script or test that proves it), commit with message `Phase N complete: <summary>`, and update `CLAUDE.md`'s current-phase line.
- Announce: "Phase N complete. Recommend model per Spec §10 for Phase N+1." (I handle model switching manually.)

Phase-specific notes:
- **Phase 1:** If `fugashi`/UniDic installation fails in this environment (UniDic is a ~1GB separate download), implement the tokenizer behind an interface, stub it with a fake tokenizer for tests, and log it in `HANDOFF.md` as host-machine work. Same pattern for any package that won't install here.
- **Phase 2 (PWA):** Build and verify with `npm run build` + component tests. You cannot test on a phone or over Tailscale — note manual verification steps in `HANDOFF.md`.
- **Phase 3:** Build the full Gemini analysis pass with schema validation, retries, and the fallback chain. If no API key yet, run it against a mocked client in tests and mark live verification as a handoff item. The `/ask` endpoint should treat Ollama as unreachable-by-default here — implement it, test with a mock, hand off live testing.

## Hard boundaries — do NOT attempt

- **Anything requiring the GPU**: WhisperX, TTS generation, Ollama inference. Define the interfaces (`AudioAligner`, `TTSEngine`), write stubs that return obviously-fake data, write the tests that real implementations must pass, and hand off.
- **Tailscale, networking config, or running persistent servers** beyond transient test runs.
- Downloading large models or copyrighted content.
- Installing anything system-wide outside the project venv/node_modules.

## Handoff discipline

`HANDOFF.md` is the contract for finishing this project in another tool (Copilot + Opus 4.8 on the host machine). Keep it current at all times. Every stub gets an entry:

```
### tts_engine.synthesize()
- Status: STUB (returns 1s silence wav)
- Why stubbed: needs CUDA + GPT-SoVITS on host GPU
- Interface contract: synthesize(text: str, lang: str, voice: str) -> Path to wav
- Tests the real impl must pass: tests/audio/test_tts_contract.py
- Suggested first prompt for the next agent: "..."
```

Also maintain a "Manual verification needed" list (phone testing, Tailscale, live Gemini run, etc.).

## Working style

- Plan before each phase: write a short `docs/plan-phase-N.md`, then execute it.
- Commit early and often with meaningful messages; never leave the repo in a broken state at a commit.
- Prefer boring, well-documented libraries already named in the spec. No speculative abstractions beyond what the spec defines.
- If you make a judgment call the spec doesn't cover, log it in `docs/decisions.md` (one line each: decision, reason).
- Keep a running `STATUS.md` (3–6 bullets: what's done, what's in progress, what's blocked) so I can glance at progress anytime.

## When to stop and ask me

Only for: missing spec file, `.env` secrets (ask once, keep working meanwhile), a destructive action outside this directory, a spec contradiction you cannot resolve by following §3's decisions, or completing Phase 3.

## Definition of done (for THIS session's scope)

- Phases 1–3 exit criteria demonstrably met (with stubs only where the hard boundaries forced them)
- Synthetic-book eval runs end-to-end: compile the synthetic pair → bundle → alignment confidence scores correlate with the liberty log → analysis pass (live or mocked) produces schema-valid commentary
- PWA builds clean and renders a compiled bundle with script toggles and layer-1 tap lookup
- `HANDOFF.md` complete enough that a fresh agent on the host machine can finish Phases 4–5 without asking me what's missing
- Final summary: what was built, test coverage, every stub, and the exact first prompt I should give the next agent

Begin with Step 0.
