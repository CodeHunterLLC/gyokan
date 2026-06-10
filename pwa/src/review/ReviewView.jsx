import React, { useEffect, useMemo, useState } from "react";
import { applyReview, dueCards, renderBack, renderFront, FRONT_TYPES }
  from "../srs/logic.js";
import { allCards, appendLog, saveCards } from "../srs/store.js";
import { syncNow } from "../srs/sync.js";

// Review UI (SPEC §6): FSRS daily queue, configurable front, 4-button rating,
// back shows reading/gloss/source sentence. Jump-back-to-book is wired via
// onJumpToBook (App decides whether the bundle is available).
// HOST-VERIFY alongside the sql.js store.
export default function ReviewView({ onClose, onJumpToBook }) {
  const [cards, setCards] = useState(null);
  const [queue, setQueue] = useState([]);
  const [flipped, setFlipped] = useState(false);
  const [frontType, setFrontType] = useState(
    localStorage.getItem("pr-front-type") || "cloze");
  const [done, setDone] = useState(0);

  useEffect(() => {
    (async () => {
      await syncNow();                      // opportunistic pull
      const all = await allCards();
      setCards(all);
      setQueue(dueCards(all));
    })();
  }, []);

  const current = queue[0] ?? null;
  const card = useMemo(
    () => (current ? { ...current, front_config: { type: frontType } } : null),
    [current, frontType]);

  async function rate(rating) {
    const { card: updated, log } = applyReview(current, rating);
    const rest = queue.slice(1);
    // "Again" goes back into today's queue tail
    setQueue(updated.fsrs_state.interval_days === 0
      ? [...rest, updated] : rest);
    setCards((cs) => cs.map((c) => (c.id === updated.id ? updated : c)));
    setFlipped(false);
    setDone((d) => d + 1);
    await saveCards([updated]);
    await appendLog(log);
    syncNow();                              // fire-and-forget push
  }

  if (cards === null) return <div className="status">Loading deck…</div>;

  return (
    <div className="review">
      <header className="appbar">
        <button onClick={onClose} aria-label="back">←</button>
        <h1>Review — {queue.length} due</h1>
        <select value={frontType} aria-label="front type"
                onChange={(e) => {
                  setFrontType(e.target.value);
                  localStorage.setItem("pr-front-type", e.target.value);
                }}>
          {FRONT_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
        </select>
      </header>
      {!current ? (
        <div className="status">
          {done ? `Done — ${done} reviews. 🎉` : "Nothing due. Go read!"}
        </div>
      ) : (
        <div className="card review-card" data-testid="review-card">
          <div className="front">{renderFront(card).prompt}
            {renderFront(card).hint && (
              <div className="status">{renderFront(card).hint}</div>)}
          </div>
          {!flipped ? (
            <button className="flip" onClick={() => setFlipped(true)}>
              show answer
            </button>
          ) : (
            <>
              <Back card={card} onJumpToBook={onJumpToBook} />
              <div className="ratings">
                <button onClick={() => rate(1)}>again</button>
                <button onClick={() => rate(2)}>hard</button>
                <button onClick={() => rate(3)}>good</button>
                <button onClick={() => rate(4)}>easy</button>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}

function Back({ card, onJumpToBook }) {
  const b = renderBack(card);
  return (
    <div className="back">
      <div className="word">{b.expression}
        <span className="reading">{b.reading}</span></div>
      <ol>{b.glosses.map((g, i) => <li key={i}>{g}</li>)}</ol>
      <p className="sentence">{b.sentence}</p>
      <p className="status">{b.sentenceTranslation}</p>
      {onJumpToBook && card.book_id && card.paragraph_ref && (
        <button onClick={() => onJumpToBook(card.book_id, card.paragraph_ref)}>
          open in book
        </button>
      )}
      <div className="status">{b.source}</div>
    </div>
  );
}
