import React from "react";

/** Library list item showing both JP and EN source titles for one bundle. */
export default function LibraryCard({
  titleJp,
  titleEn,
  meta,
  onOpen,
  action,
  actionLabel,
  actionDisabled,
  progress,
}) {
  return (
    <article className="library-card">
      <button type="button" className="library-card__main" onClick={onOpen}>
        <div className="library-card__titles">
          <div className="library-card__col">
            <div className="library-card__title">{titleJp || "—"}</div>
          </div>
          <div className="library-card__divider" aria-hidden="true" />
          <div className="library-card__col">
            <div className="library-card__title library-card__title--en">
              {titleEn || "—"}
            </div>
          </div>
        </div>
        {meta && <div className="library-card__meta">{meta}</div>}
      </button>
      {action && (
        <button
          type="button"
          className="library-card__action"
          disabled={actionDisabled}
          onClick={(e) => { e.stopPropagation(); action(); }}
        >
          {progress != null ? `${Math.round(progress * 100)}%` : actionLabel}
        </button>
      )}
    </article>
  );
}
