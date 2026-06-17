import React, { useMemo, useRef } from "react";
import Paragraph from "./Paragraph.jsx";
import EnParagraph from "./EnParagraph.jsx";
import { createGestureController } from "./gestures.js";

/** One aligned JP↔EN paragraph pair — layout follows reader mode. */
export default function ParagraphChunk({
  chunk,
  layout,
  bundle,
  mode,
  density,
  highlighted,
  onLookup,
  onSpeak,
  onAsk,
}) {
  const showJp = layout !== "en" && chunk.jp;
  const showEn = layout !== "jp" && chunk.enParagraphs?.length;
  const stack = layout === "stacked";
  const askParagraphId = chunk.jp?.id ?? chunk.enParagraphs?.[0]?.id;
  const handlers = useRef({ onLookup, onSpeak, onAsk });
  handlers.current = { onLookup, onSpeak, onAsk };

  const jpGesture = useMemo(
    () => createGestureController({
      onSingle: (payload) => {
        if (payload?.token) {
          handlers.current.onLookup(payload.token, payload.paragraphId);
        }
      },
      onDouble: () => handlers.current.onSpeak(chunk, "jp"),
      onLongPress: () => {
        if (chunk.jp?.id) handlers.current.onAsk(chunk.jp.id);
      },
    }),
    [chunk],
  );

  const enGesture = useMemo(
    () => createGestureController({
      onSingle: (payload) => {
        if (payload?.token) {
          handlers.current.onLookup(payload.token, payload.paragraphId);
        }
      },
      onDouble: () => handlers.current.onSpeak(chunk, "en"),
      onLongPress: () => {
        if (askParagraphId) handlers.current.onAsk(askParagraphId);
      },
    }),
    [chunk, askParagraphId],
  );

  function bindToken(gesture, tapKey, token, paragraphId) {
    return {
      onClick: (e) => {
        e.stopPropagation();
        if (!token) return;
        gesture.tap(tapKey, { token, paragraphId });
      },
    };
  }

  const jpTapKey = `jp-${chunk.id}`;
  const enTapKey = `en-${chunk.id}`;

  return (
    <article
      className={`para-chunk${chunk.liberties ? " para-chunk--liberty" : ""}${highlighted ? " para-chunk--playing" : ""}`}
      data-testid="para-chunk"
    >
      {chunk.liberties && (
        <div className="para-chunk__badge" title="Alignment note">
          ⚠ {chunk.relation}
        </div>
      )}
      <div className={`para-chunk__grid${stack ? " para-chunk__grid--stack" : ""}`}>
        {showJp && (
          <div
            className="para-chunk__side para-chunk__side--jp"
            lang="ja"
            {...jpGesture.pointerProps}
            onClick={() => jpGesture.tap(jpTapKey, { blank: true })}
          >
            <Paragraph
              tokens={bundle.tokens(chunk.jp.id)}
              mode={mode}
              density={density}
              highlighted={highlighted}
              bindToken={(token) => bindToken(
                jpGesture, jpTapKey, token, chunk.jp.id,
              )}
            />
          </div>
        )}
        {showEn && (
          <div
            className="para-chunk__side para-chunk__side--en"
            lang="en"
            {...enGesture.pointerProps}
            onClick={() => enGesture.tap(enTapKey, { blank: true })}
          >
            {chunk.enParagraphs.map((p) => (
              <EnParagraph
                key={p.id}
                text={p.text}
                bindToken={(word) => bindToken(
                  enGesture,
                  enTapKey,
                  { surface: word, lemma: word, reading_kana: "", pos: "word",
                    conj_type: null, conj_form: null, jmdict_id: null },
                  p.id,
                )}
              />
            ))}
          </div>
        )}
        {!showJp && !showEn && (
          <p className="para-chunk__empty">(empty alignment)</p>
        )}
      </div>
    </article>
  );
}
