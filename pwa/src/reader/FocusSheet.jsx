import React, { useMemo, useState } from "react";
import { focusDataForParagraph } from "../focus.js";
import { ask } from "../api.js";

// Paragraph focus mode (SPEC §6): side-by-side JP/EN + translation commentary,
// nuance flags, grammar highlights; liberties badge on low confidence/gaps;
// layer-3 ask box (online only, answers cached server-side in ask_cache).
export default function FocusSheet({ bundleId, bundle, paragraphId, onClose }) {
  const data = useMemo(
    () => focusDataForParagraph(bundle, paragraphId),
    [bundle, paragraphId]
  );
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState(null);
  const [busy, setBusy] = useState(false);
  const [askError, setAskError] = useState(null);

  async function submit() {
    if (!question.trim() || busy) return;
    setBusy(true);
    setAskError(null);
    try {
      const res = await ask({
        bundle_id: bundleId,
        scope_type: "alignment_group",
        scope_id: data.groupId,
        question: question.trim(),
      });
      setAnswer(res);
    } catch (e) {
      setAskError("Ask needs the server — offline or unreachable.");
    } finally {
      setBusy(false);
    }
  }

  if (!data) return null;
  const a = data.analysis;

  return (
    <>
      <div className="sheet-backdrop" onClick={onClose} data-testid="backdrop" />
      <div className="sheet" role="dialog" aria-label="paragraph focus">
        {data.liberties && (
          <div className="badge-liberty" data-testid="liberty-badge">
            ⚠ translator liberties — {data.relation},
            confidence {data.confidence.toFixed(2)}
          </div>
        )}
        <div className="focus-pair">
          <div className="focus-jp">
            {data.jpTexts.length ? data.jpTexts.map((t, i) => <p key={i}>{t}</p>)
              : <p className="status">(no Japanese source — added by translator)</p>}
          </div>
          <div className="focus-en">
            {data.enTexts.length ? data.enTexts.map((t, i) => <p key={i}>{t}</p>)
              : <p className="status">(dropped in translation)</p>}
          </div>
        </div>
        {a ? (
          <>
            {a.translation_notes?.length > 0 && (
              <section>
                <h3>Translation notes</h3>
                {a.translation_notes.map((n, i) => (
                  <p key={i}><b>{n.type}</b> — {n.note}</p>
                ))}
              </section>
            )}
            {a.grammar_highlights?.length > 0 && (
              <section>
                <h3>Grammar</h3>
                {a.grammar_highlights.map((h, i) => (
                  <p key={i}><b>{h.pattern}</b> — {h.explanation}</p>
                ))}
              </section>
            )}
            {a.nuance_flags?.length > 0 && (
              <section>
                <h3>Nuance</h3>
                {a.nuance_flags.map((f, i) => <p key={i}>{f}</p>)}
              </section>
            )}
            <div className="status">source: {a.analysis_source}</div>
          </>
        ) : (
          <div className="status">
            No compile-time commentary in this bundle (analysis pass not run).
          </div>
        )}
        <section className="ask">
          <h3>Ask</h3>
          <textarea
            value={question}
            placeholder="Ask about this paragraph…"
            onChange={(e) => setQuestion(e.target.value)}
            rows={2}
          />
          <button onClick={submit} disabled={busy || !question.trim()}>
            {busy ? "asking…" : "ask"}
          </button>
          {askError && <div className="status error">{askError}</div>}
          {answer && (
            <div className="ask-answer" data-testid="ask-answer">
              <p>{answer.answer}</p>
              <div className="status">
                {answer.model}{answer.cached ? " (cached)" : ""}
              </div>
            </div>
          )}
        </section>
      </div>
    </>
  );
}
