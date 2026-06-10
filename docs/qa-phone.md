# Phone QA script (Tailscale) — tick every box, in order

Setup: server running with BUNDLES_DIR containing the synthetic bundle
(+ audio pack from the stub or real TTS), SERVE_PWA_DIST=pwa/dist.
Phone on the tailnet, browser → http://<ts-ip>:8500.

## Install + library
- [ ] PWA installs to home screen (manifest icon + name show correctly)
- [ ] Library lists the synthetic book under "On the server"
- [ ] Download stores it under "On this device" with a size readout

## Reading
- [ ] Book opens to chapter 1; JP text renders with furigana
- [ ] Script toggle: kana mode and romaji mode both render
- [ ] Furigana density: all / rare / none visibly differ
- [ ] Tap a word → bottom sheet shows gloss, reading, POS; conjugated verbs
      show "lemma → surface (form)" line
- [ ] Tap 言わなかった (ch1) → layer-2 grammar highlight appears (if analysis
      pass was run on this bundle)
- [ ] "+ add to deck" on a token → button flips to "✓ added"
- [ ] Long-press a paragraph → focus sheet: JP/EN side-by-side
- [ ] Focus a merge/drop paragraph → "translator liberties" badge shows
- [ ] Ask box: question returns an answer online; repeat of the same
      question marks "(cached)"
- [ ] Chapter prev/next works; scroll somewhere, close book, reopen →
      position restored

## Offline (the core promise)
- [ ] Airplane mode ON: app relaunches from home screen
- [ ] Reading, script toggles, tap-lookup, focus sheet all work offline
- [ ] Ask box fails gracefully ("offline" message, no crash)
- [ ] Review deck works offline; ratings persist
- [ ] Airplane mode OFF: review syncs (check server srs.sqlite or second
      device)

## Audio (after Phase 4 seams)
- [ ] ♪ on a paragraph plays JP TTS; playing paragraph is highlighted
- [ ] Continuous play advances to the next paragraph
- [ ] EN m4b playback shows word-level karaoke highlight
- [ ] JP→EN toggle mid-playback jumps to the aligned counterpart paragraph
- [ ] Speed 0.5×–2× audibly changes; survives paragraph advance
- [ ] Settings → storage: "get audio" downloads pack; audio then plays in
      airplane mode; "drop audio" frees the space

## Settings
- [ ] API address change + reload still reaches the server
- [ ] Ask preference local/cloud changes the answering model (check the
      model line under the answer)
- [ ] Light theme renders legibly everywhere
- [ ] Delete bundle removes it from the device (and library shows it as
      downloadable again)

## Issues found (file here, fix later)
- …
