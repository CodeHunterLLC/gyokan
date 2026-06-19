// E-reader pagination (pure & node-testable). The Pager component measures each
// reading unit's rendered height in the browser, then this greedy packer assigns
// units to pages that fit the available viewport — so pages reflow to screen /
// window size. We paginate by measured height (not character count) because
// furigana, CJK width and wrapping make character counts unreliable.

/**
 * Greedily pack unit heights into pages no taller than pageHeight.
 * A unit taller than pageHeight gets its own (overflowing) page.
 */
export function packIntoPages(heights, pageHeight, gap = 0) {
  if (!heights || !heights.length) return [];
  const limit = pageHeight > 0 ? pageHeight : Infinity;
  const pages = [];
  let cur = [];
  let used = 0;
  for (let i = 0; i < heights.length; i += 1) {
    const h = Math.max(0, heights[i] || 0);
    const add = cur.length ? h + gap : h;
    if (cur.length && used + add > limit) {
      pages.push(cur);
      cur = [];
      used = 0;
    }
    cur.push(i);
    used += cur.length === 1 ? h : add;
  }
  if (cur.length) pages.push(cur);
  return pages;
}

/** Which page (0-based) holds a given unit index. -1 if not found. */
export function pageOfUnit(pages, unitIndex) {
  for (let p = 0; p < pages.length; p += 1) {
    if (pages[p].includes(unitIndex)) return p;
  }
  return -1;
}

/** Clamp a page number into [0, total-1] (0 when empty). */
export function clampPage(page, total) {
  if (!total) return 0;
  return Math.max(0, Math.min(total - 1, page | 0));
}

/** Parse a user "jump to page" entry (1-based) into a clamped 0-based index. */
export function parseJumpTo(value, total) {
  const n = parseInt(String(value), 10);
  if (Number.isNaN(n)) return null;
  return clampPage(n - 1, total);
}
