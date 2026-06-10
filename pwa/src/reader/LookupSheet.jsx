import React, { useMemo } from "react";
import { conjugationSummary } from "../script.js";

// Layer-1 lookup (SPEC §6): everything below comes straight from the bundle —
// no network. Layers 2 (cached insight) and 3 (/ask) arrive with Phase 3.
export default function LookupSheet({ token, bundle, onClose }) {
  const entry = useMemo(
    () => (token.jmdict_id ? bundle.gloss(token.jmdict_id) : null),
    [token, bundle]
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
      </div>
    </>
  );
}
