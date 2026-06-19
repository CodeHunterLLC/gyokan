import React, { useMemo } from "react";
import { conjugationSummary } from "../script.js";
import { highlightForToken, focusDataForParagraph } from "../focus.js";
import { newCardFromToken } from "../srs/logic.js";
import { saveCards } from "../srs/store.js";

// Layered lookup (SPEC §6): layer 1 = JMdict from the bundle (offline);
// layer 2 = the compile-time grammar highlight covering this token (offline).
// NON-MODAL: no dimming backdrop, so the page stays bright and the same word
// remains tappable — tapping it again (or the 🔊 button) speaks it in isolation.
export default function LookupSheet({
  token, paragraphId, bundle, bundleId, onClose, onSpeak,
}) {
  const [added, setAdded] = React.useState(false);
  const entry = useMemo(
    () => (token.jmdict_id ? bundle.gloss(token.jmdict_id) : null),
    [token, bundle],
  );
  const highlight = useMemo(
    () => (paragraphId ? highlightForToken(bundle, paragraphId, token) : null),
    [bundle, paragraphId, token],
  );
  const conj = conjugationSummary(token);

  async function addToDeck() {
    const para = paragraphId ? bundle.paragraphById(paragraphId) : null;
    const fd = paragraphId ? focusDataForParagraph(bundle, paragraphId) : null;
    const card = newCardFromToken(
      { ...token, paragraph_id: paragraphId ?? null },
      para?.text ?? "", fd?.enTexts?.join(" ") ?? "", bundleId ?? "", entry);
    await saveCards([card]);
    setAdded(true);
  }

  return (
    <div className="sheet sheet--lookup" role="dialog" aria-label="dictionary">
      <div className="sheet__head">
        <div className="sheet__word">
          <span className="word">{token.lemma || token.surface}</span>
          <span className="reading">{entry?.reading || token.reading_kana}</span>
        </div>
        <div className="sheet__actions">
          {onSpeak && (
            <button type="button" className="sheet__speak" title="Hear this word"
                    aria-label="hear this word" onClick={onSpeak}>🔊</button>
          )}
          <button type="button" className="sheet__close" title="close"
                  aria-label="close lookup" onClick={onClose}>✕</button>
        </div>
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
      <button className="add-deck" onClick={addToDeck} disabled={added}
              data-testid="add-to-deck">
        {added ? "✓ added" : "+ add to deck"}
      </button>
      {highlight && (
        <div className="layer2" data-testid="layer2">
          <h3>{highlight.pattern}</h3>
          <p>{highlight.explanation}</p>
        </div>
      )}
    </div>
  );
}
