import React, { useMemo } from "react";

export function enWordKey(paragraphId, index) {
  return `en:${paragraphId}:${index}`;
}

/** English text as single-click words. First click selects + looks up; clicking
 * the already-selected word speaks just that word (parent handles onWord). */
export default function EnParagraph({ text, paragraphId, selectedKey, onWord }) {
  const words = useMemo(() => splitWords(text), [text]);
  return (
    <p className="en-para" data-testid="en-para">
      {words.map((w, i) => {
        if (!w.word) return <span key={i}>{w.raw}</span>;
        const key = enWordKey(paragraphId, i);
        const cls = `tok tok-tappable tok-en${key === selectedKey ? " tok-selected" : ""}`;
        const token = {
          surface: w.word, lemma: w.word, reading_kana: "", pos: "word",
          conj_type: null, conj_form: null, jmdict_id: null,
        };
        return (
          <span
            key={i}
            className={cls}
            data-testid="tok-en"
            onClick={(e) => { e.stopPropagation(); onWord(key, token, paragraphId, "en"); }}
          >
            {w.raw}
          </span>
        );
      })}
    </p>
  );
}

function splitWords(text) {
  return (text || "").split(/(\s+|[.,!?;:"'()—–-]+)/).map((raw, i) => ({
    raw,
    word: /^\s+$/.test(raw) || /^[.,!?;:"'()—–-]+$/.test(raw) ? null : raw,
    key: i,
  }));
}
