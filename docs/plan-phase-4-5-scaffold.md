# Plan — Phases 4–5 scaffold (sandbox session 2)

Goal: skeleton-implement everything that doesn't need the GPU/host toolchain,
so the IDE agent (Copilot) only fills clearly-marked engine internals.

Phase 4 (audio):
- stage5_audio: FULL orchestration, runs end-to-end against stubs today
  (EN audiobook → transcode → align → audio_segment rows incl. word timings;
  JP/EN per-paragraph TTS → wav per paragraph + rows). ffmpeg transcode is
  real and tested (ffmpeg exists in sandbox).
- audio_segment gains words_json (word-level karaoke needs storage; SPEC §5
  schema predates that detail — logged in decisions).
- WhisperXAligner: rollup/normalization logic IMPLEMENTED + tested; the
  whisperx inference call is the only NotImplementedError seam.
- TTS engine skeletons (Style-Bert-VITS2, GPT-SoVITS): constructor/contract
  + TODO map; synthesize() is the seam.
- API: audio pack manifest + file endpoints (service layer tested).
- PWA: karaoke/segment pure logic (node-tested), AudioController + player UI,
  audio pack download to OPFS (host-verified).

Phase 5 (SRS):
- FSRS-4.5: COMPLETE implementation, Python + JS, cross-language parity tests
  (pure algorithm — no host dependency; exact-weights sanity vs py-fsrs is a
  host checkbox).
- Device-local SRS DB (sql.js + OPFS) with card/review_log per SPEC §5;
  add-to-deck from LookupSheet/FocusSheet; ReviewView with configurable front.
- /srs/sync: server store + last-write-wins merge, fully tested in-sandbox.
- Anki export: framework-free note builder (tested) + genanki-backed endpoint
  skeleton (host-verified).
Deploy: deploy/ systemd units + README for the home server.
