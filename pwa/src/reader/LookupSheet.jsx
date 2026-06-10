import React, { useMemo } from "react";
import { conjugationSummary } from "../script.js";
import { highlightForToken } from "../focus.js";

// Layered lookup (SPEC §6): layer 1 = JMdict from the bundle (offline);
// layer 2 = the compile-time grammar highlight covering this token (offline).
// Layer 3 (free-form ask) lives in the paragraph FocusSheet.
export default function LookupSheet({ token, paragraphId, bundle, onClose }) {
  const entry = useMemo(
    () => (token.jmdict_id ? bundle.gloss(token.jmdict_id) : null),
    [token, bundle]
  );
  const highlight = useMemo(
    () => (paragraphId ? highlightForToken(bundle, paragraphId, token) : null),
    [bundle, paragraphId, token]
  );
  const conj = conjugationSummary(token);

  return (
    <>
      <div className="sheet-backdrop" onClick={onClose} data-testid="backdrop" />
      <div className="sheet" role="dialog" aria-label="dictionary">
        <div>
          <span className="word">{token.lemma || token.surface}</span>
          <span className="reading">{entry?.reading || token.reading_kana}</span>
        </div>
        <div className="pos">{token.pos}{token.conj_type ? ` · ${token.conj_type}` : ""}</div>
        {conj && <div className="conj">{conj}</div>}
        {entry ? (
          <ol>
            {entry.glosses.map((g, i) => <li key={i}>{g}</li>)}
          </ol>
        ) : (
          <div className="status">No dictionary entry in this bundle.</div>
        )}
        {highlight && (
          <div className="layer2" data-testid="layer2">
            <h3>{highlight.pattern}</h3>
            <p>{highlight.explanation}</p>
          </div>
        )}
      </div>
    </>
  );
}
