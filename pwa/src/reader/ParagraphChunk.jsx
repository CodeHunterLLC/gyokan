import React, { useMemo, useRef } from "react";
import Paragraph from "./Paragraph.jsx";
import EnParagraph from "./EnParagraph.jsx";
import { createGestureController } from "./gestures.js";

const LEVEL_GLYPH = { high: "●", medium: "◐", low: "○" };

/** One reading unit (paragraph or sentence) rendered per layout/flip.
 * - tokens are single-click (select → lookup; click selected → speak word)
 * - double-tap blank area of a side speaks the whole side (per-sentence)
 * - long-press a side opens the focus/ask sheet
 * Flip swaps the VISUAL order of the two sides only; each side keeps its real
 * language, so TTS always routes by language, never by position. */
export default function ParagraphChunk({
  unit,
  layout,
  flipped,
  mode,
  density,
  highlighted,
  selectedKey,
  onWord,
  onSpeakSide,
  onAsk,
}) {
  const showJp = layout !== "en" && unit.jp;
  const showEn = layout !== "jp" && unit.en;
  const stack = layout === "stacked";
  const askId = unit.jp?.paragraphId ?? unit.en?.paragraphIds?.[0];

  const handlers = useRef({ onSpeakSide, onAsk });
  handlers.current = { onSpeakSide, onAsk };

  const jpGesture = useMemo(
    () => createGestureController({
      onSingle: () => {},
      onDouble: () => handlers.current.onSpeakSide(unit, "jp"),
      onLongPress: () => { if (askId != null) handlers.current.onAsk(askId); },
    }),
    [unit, askId],
  );
  const enGesture = useMemo(
    () => createGestureController({
      onSingle: () => {},
      onDouble: () => handlers.current.onSpeakSide(unit, "en"),
      onLongPress: () => { if (askId != null) handlers.current.onAsk(askId); },
    }),
    [unit, askId],
  );

  const jpSide = showJp ? (
    <div
      key="jp"
      className="para-chunk__side para-chunk__side--jp"
      lang="ja"
      {...jpGesture.pointerProps}
      onClick={() => jpGesture.tap(`jp-${unit.id}`, { blank: true })}
    >
      <Paragraph
        tokens={unit.jp.tokens}
        mode={mode}
        density={density}
        highlighted={highlighted}
        paragraphId={unit.jp.paragraphId}
        selectedKey={selectedKey}
        onWord={onWord}
      />
    </div>
  ) : null;

  const enSide = showEn ? (
    <div
      key="en"
      className="para-chunk__side para-chunk__side--en"
      lang="en"
      {...enGesture.pointerProps}
      onClick={() => enGesture.tap(`en-${unit.id}`, { blank: true })}
    >
      {unit.en.pieces.map((piece, i) => (
        <EnParagraph
          key={i}
          text={piece}
          paragraphId={unit.en.paragraphIds[i] ?? unit.en.paragraphIds[0] ?? i}
          selectedKey={selectedKey}
          onWord={onWord}
        />
      ))}
    </div>
  ) : null;

  const sides = flipped ? [enSide, jpSide] : [jpSide, enSide];
  const pair = unit.kind === "sentence" ? unit.pair : null;
  const showPairBadge = pair && pair.level !== "high";

  return (
    <article
      className={`para-chunk${unit.liberties ? " para-chunk--liberty" : ""}${highlighted ? " para-chunk--playing" : ""}`}
      data-testid="para-chunk"
    >
      {unit.liberties && unit.kind !== "sentence" && (
        <div className="para-chunk__badge" title="Alignment note">
          ⚠ {unit.relation}
        </div>
      )}
      {showPairBadge && (
        <div
          className={`para-chunk__conf para-chunk__conf--${pair.level}`}
          title={pair.suggestion || ""}
        >
          {LEVEL_GLYPH[pair.level]} pairing: {pair.level}
        </div>
      )}
      <div className={`para-chunk__grid${stack ? " para-chunk__grid--stack" : ""}`}>
        {sides}
        {!showJp && !showEn && (
          <p className="para-chunk__empty">(empty alignment)</p>
        )}
      </div>
    </article>
  );
}
