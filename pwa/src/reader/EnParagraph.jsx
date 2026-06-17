import React, { useMemo } from "react";

/** English paragraph as tappable words (dictionary shows surface only). */
export default function EnParagraph({ text, bindToken }) {
  const words = useMemo(() => splitWords(text), [text]);

  return (
    <p className="en-para" data-testid="en-para">
      {words.map((w, i) => {
        if (!w.word) {
          return <span key={i}>{w.raw}</span>;
        }
        const props = bindToken(w.word);
        return (
          <span
            key={i}
            className="tok tok-tappable tok-en"
            data-testid="tok-en"
            {...props}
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
