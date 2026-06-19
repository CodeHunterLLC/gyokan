import React, { useEffect, useState } from "react";
import { LAYOUT_MODES } from "../alignedBlocks.js";
import { GRANULARITIES } from "../viewPrefs.js";
import { SCRIPT_MODES, FURIGANA_DENSITY } from "../script.js";
import { fetchEdgeVoices, fetchOfflineVoices } from "../api.js";
import {
  FALLBACK_EDGE_EN,
  FALLBACK_EDGE_JP,
  FALLBACK_OFFLINE_EN,
  FALLBACK_OFFLINE_JP,
} from "../audio/voicePrefs.js";

function VoiceSelect({ label, value, options, onChange, hint }) {
  return (
    <label className="reader-menu__voice-row">
      <span className="reader-menu__voice-label">{label}</span>
      <select value={value} aria-label={label} onChange={(e) => onChange(e.target.value)}>
        {options.map((o) => (
          <option key={o.id} value={o.id}>{o.label}</option>
        ))}
      </select>
      {hint && <span className="reader-menu__voice-hint">{hint}</span>}
    </label>
  );
}

/** Hamburger drawer: layout, granularity, chapter, furigana, voice options. */
export default function ReaderMenu({
  open,
  onClose,
  layout,
  onLayout,
  granularity,
  onGranularity,
  flipped,
  onFlip,
  chapterIdx,
  chapters,
  onChapter,
  mode,
  onMode,
  density,
  onDensity,
  showScriptOpts,
  voicePrefs,
  onVoicePrefsChange,
}) {
  const [edgeEn, setEdgeEn] = useState(FALLBACK_EDGE_EN);
  const [edgeJp, setEdgeJp] = useState(FALLBACK_EDGE_JP);
  const [offlineEn, setOfflineEn] = useState(FALLBACK_OFFLINE_EN);
  const [offlineJp, setOfflineJp] = useState(FALLBACK_OFFLINE_JP);

  useEffect(() => {
    if (!open) return;
    fetchEdgeVoices("en").then((rows) => {
      if (rows?.length) setEdgeEn(rows.map((r) => ({ id: r.id, label: r.label })));
    }).catch(() => {});
    fetchEdgeVoices("ja").then((rows) => {
      if (rows?.length) setEdgeJp(rows.map((r) => ({ id: r.id, label: r.label })));
    }).catch(() => {});
    fetchOfflineVoices().then((cat) => {
      if (cat.en?.length) setOfflineEn(cat.en);
      if (cat.jp?.length) setOfflineJp(cat.jp);
    }).catch(() => {});
  }, [open]);

  if (!open) return null;

  const isParallelish = layout === "parallel" || layout === "stacked";

  function setPref(key, val) {
    onVoicePrefsChange({ ...voicePrefs, [key]: val });
  }

  return (
    <>
      <div className="sheet-backdrop" onClick={onClose} aria-hidden="true" />
      <aside className="reader-menu" role="dialog" aria-label="Reading options">
        <header className="reader-menu__head">
          <h2>Reading options</h2>
          <button type="button" className="reader-menu__close" onClick={onClose}
                  aria-label="close">✕</button>
        </header>

        <section className="reader-menu__section">
          <h3>Layout</h3>
          <div className="reader-menu__pills">
            {LAYOUT_MODES.map((m) => (
              <button
                key={m.id}
                type="button"
                className={`menu-pill${layout === m.id ? " menu-pill--active" : ""}`}
                onClick={() => onLayout(m.id)}
              >
                {m.label}
              </button>
            ))}
          </div>
          {isParallelish && (
            <label className="reader-menu__toggle">
              <input type="checkbox" checked={flipped}
                     onChange={(e) => onFlip(e.target.checked)} />
              <span>Flip order (show English first)</span>
            </label>
          )}
        </section>

        <section className="reader-menu__section">
          <h3>Show as</h3>
          <div className="reader-menu__pills">
            {GRANULARITIES.map((g) => (
              <button
                key={g.id}
                type="button"
                className={`menu-pill${granularity === g.id ? " menu-pill--active" : ""}`}
                onClick={() => onGranularity(g.id)}
              >
                {g.label}
              </button>
            ))}
          </div>
          <p className="reader-menu__voice-note">
            Sentence pairs are best-effort (translators reorder/merge lines) —
            each pair shows a confidence dot; switch to Paragraph or Page when
            it looks off.
          </p>
        </section>

        <section className="reader-menu__section">
          <h3>Chapter</h3>
          <select value={chapterIdx} aria-label="chapter"
                  onChange={(e) => onChapter(Number(e.target.value))}>
            {chapters.map((c, i) => (
              <option key={c.id} value={i}>
                {c.title_jp || c.title_en || `Chapter ${i + 1}`}
                {c.title_en && c.title_jp && c.title_jp !== c.title_en
                  ? ` — ${c.title_en}` : ""}
              </option>
            ))}
          </select>
        </section>

        <section className="reader-menu__section reader-menu__section--voices">
          <h3>Voice &amp; audio</h3>
          <label className="reader-menu__toggle">
            <input
              type="checkbox"
              checked={voicePrefs.preferOffline}
              onChange={(e) => setPref("preferOffline", e.target.checked)}
            />
            <span>Prefer offline clips when available (default: Edge online)</span>
          </label>
          <p className="reader-menu__voice-note">
            Audio always plays one sentence at a time, in each line&apos;s own
            language.
          </p>
          <VoiceSelect
            label="English · online (Edge)"
            value={voicePrefs.edgeEn}
            options={edgeEn}
            onChange={(v) => setPref("edgeEn", v)}
          />
          <VoiceSelect
            label="English · offline (XTTS)"
            value={voicePrefs.offlineEn}
            options={offlineEn}
            onChange={(v) => setPref("offlineEn", v)}
            hint="compile-time"
          />
          <VoiceSelect
            label="Japanese · online (Edge)"
            value={voicePrefs.edgeJp}
            options={edgeJp}
            onChange={(v) => setPref("edgeJp", v)}
          />
          <VoiceSelect
            label="Japanese · offline (SBV2 style)"
            value={voicePrefs.offlineJp}
            options={offlineJp}
            onChange={(v) => setPref("offlineJp", v)}
            hint="compile-time"
          />
        </section>

        {showScriptOpts && (
          <section className="reader-menu__section">
            <h3>Japanese script</h3>
            <select value={mode} aria-label="script mode"
                    onChange={(e) => onMode(e.target.value)}>
              {SCRIPT_MODES.map((m) => (
                <option key={m} value={m}>{m}</option>
              ))}
            </select>
            {mode === "furigana" && (
              <>
                <h3>Furigana</h3>
                <select value={density} aria-label="furigana density"
                        onChange={(e) => onDensity(e.target.value)}>
                  {FURIGANA_DENSITY.map((d) => (
                    <option key={d} value={d}>{d}</option>
                  ))}
                </select>
              </>
            )}
          </section>
        )}

        <p className="reader-menu__hint">
          Tap a word to look it up · tap it again to hear it · double-tap a side
          to play it · hold to ask
        </p>
      </aside>
    </>
  );
}
