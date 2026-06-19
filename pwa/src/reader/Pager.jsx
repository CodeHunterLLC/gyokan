import React, {
  useCallback, useEffect, useLayoutEffect, useRef, useState,
} from "react";
import { clampPage, packIntoPages, parseJumpTo } from "./pagination.js";

const UNIT_GAP = 16;            // keep in sync with .pager-unit margin
const CONTROLS_ALLOWANCE = 96;  // header/controls space below the viewport top

/**
 * E-reader pager: measures every unit's rendered height in a hidden pass, packs
 * them into pages that fit the visible viewport (reflows on resize / option
 * changes), and shows one page at a time with prev/next + jump-to-page.
 *
 * @param {Array} units
 * @param {(unit:any, idx:number)=>JSX.Element} renderUnit
 * @param {string} reflowKey changes when layout/flip/script/granularity/chapter change
 * @param {string} [storageKey] persists the current page
 */
export default function Pager({ units, renderUnit, reflowKey, storageKey }) {
  const measureRef = useRef(null);
  const viewportRef = useRef(null);
  const [pages, setPages] = useState([]);
  const [page, setPage] = useState(0);
  const [measuring, setMeasuring] = useState(true);

  // Re-measure whenever the content or any layout-affecting option changes.
  useLayoutEffect(() => { setMeasuring(true); }, [reflowKey, units]);

  const remeasure = useCallback(() => {
    const m = measureRef.current;
    const vp = viewportRef.current;
    if (!m || !vp) return;
    const heights = Array.from(m.children).map(
      (k) => k.getBoundingClientRect().height);
    const top = vp.getBoundingClientRect().top;
    const avail = Math.max(200,
      window.innerHeight - top - CONTROLS_ALLOWANCE);
    const next = packIntoPages(heights, avail, UNIT_GAP);
    setPages(next);
    setPage((p) => clampPage(p, next.length));
    setMeasuring(false);
  }, []);

  useLayoutEffect(() => { if (measuring) remeasure(); });

  useEffect(() => {
    const onResize = () => setMeasuring(true);
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);

  // Restore / persist current page.
  useEffect(() => {
    if (!storageKey) return;
    const saved = parseInt(localStorage.getItem(storageKey) || "", 10);
    if (!Number.isNaN(saved)) setPage(saved);
  }, [storageKey]);
  useEffect(() => {
    if (storageKey && !measuring) {
      localStorage.setItem(storageKey, String(page));
    }
  }, [storageKey, page, measuring]);

  const total = pages.length;
  const safePage = clampPage(page, total);
  const current = pages[safePage] || [];

  return (
    <div className="pager">
      {measuring && (
        <div ref={measureRef} className="pager-measure" aria-hidden="true">
          {units.map((u, i) => (
            <div key={u.id} className="pager-unit">{renderUnit(u, i)}</div>
          ))}
        </div>
      )}
      <div ref={viewportRef} className="pager-viewport">
        {!measuring && current.map((idx) => (
          <div key={units[idx].id} className="pager-unit">
            {renderUnit(units[idx], idx)}
          </div>
        ))}
        {!measuring && total === 0 && (
          <p className="status">(nothing to page)</p>
        )}
      </div>
      <div className="pager-controls">
        <button type="button" disabled={safePage <= 0}
                onClick={() => setPage(clampPage(safePage - 1, total))}>
          ‹ page
        </button>
        <span className="pager-controls__count">
          {total ? safePage + 1 : 0} / {total}
        </span>
        <button type="button" disabled={safePage >= total - 1}
                onClick={() => setPage(clampPage(safePage + 1, total))}>
          page ›
        </button>
        <input
          type="number"
          min="1"
          max={total || 1}
          className="pager-controls__jump"
          aria-label="jump to page"
          placeholder="#"
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              const t = parseJumpTo(e.currentTarget.value, total);
              if (t != null) setPage(t);
            }
          }}
        />
      </div>
    </div>
  );
}
