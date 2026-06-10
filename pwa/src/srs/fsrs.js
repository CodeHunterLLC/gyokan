// FSRS-4.5 scheduler — EXACT mirror of src/parallel_reader/srs/fsrs.py.
// Parity is enforced by tests/test_fsrs.py (python drives this through node
// over a grid of states/ratings/elapsed days). Keep both files in sync.
export const WEIGHTS = [0.4872, 1.4003, 3.7145, 13.8206, 5.1618, 1.2298,
  0.8975, 0.031, 1.6474, 0.1367, 1.0461, 2.1072, 0.0793, 0.3246, 1.587,
  0.2272, 2.8755];
export const DECAY = -0.5;
export const FACTOR = 19.0 / 81.0;
export const DEFAULT_RETENTION = 0.9;
export const MAX_INTERVAL_DAYS = 36500;

export function retrievability(elapsedDays, stability) {
  if (stability <= 0) return 0.0;
  return Math.pow(1.0 + FACTOR * Math.max(elapsedDays, 0.0) / stability, DECAY);
}

export function intervalFor(stability, retention = DEFAULT_RETENTION) {
  const raw = stability / FACTOR * (Math.pow(retention, 1.0 / DECAY) - 1.0);
  return Math.max(1, Math.min(MAX_INTERVAL_DAYS, Math.round(raw)));
}

function initStability(rating) {
  return Math.max(WEIGHTS[rating - 1], 0.1);
}

function initDifficulty(rating) {
  // FSRS-4.5: linear in rating (exponential form is FSRS-5 — different weights).
  const d = WEIGHTS[4] - (rating - 3) * WEIGHTS[5];
  return Math.min(Math.max(d, 1.0), 10.0);
}

function nextDifficulty(d, rating) {
  let nd = d - WEIGHTS[6] * (rating - 3);
  nd = WEIGHTS[7] * initDifficulty(4) + (1.0 - WEIGHTS[7]) * nd;
  return Math.min(Math.max(nd, 1.0), 10.0);
}

function nextRecallStability(d, s, r, rating) {
  const hard = rating === 2 ? WEIGHTS[15] : 1.0;
  const easy = rating === 4 ? WEIGHTS[16] : 1.0;
  return s * (Math.exp(WEIGHTS[8]) * (11.0 - d) * Math.pow(s, -WEIGHTS[9]) *
              Math.expm1(WEIGHTS[10] * (1.0 - r)) * hard * easy + 1.0);
}

function nextForgetStability(d, s, r) {
  const ns = WEIGHTS[11] * Math.pow(d, -WEIGHTS[12]) *
             (Math.pow(s + 1.0, WEIGHTS[13]) - 1.0) *
             Math.exp(WEIGHTS[14] * (1.0 - r));
  return Math.min(ns, s);
}

/** Apply one review; state=null means a new card.
 * Ratings: 1=Again 2=Hard 3=Good 4=Easy. */
export function review(state, rating, elapsedDays = 0.0,
                       retention = DEFAULT_RETENTION) {
  if (![1, 2, 3, 4].includes(rating)) {
    throw new Error(`rating must be 1-4, got ${rating}`);
  }
  if (state == null) {
    const s = initStability(rating);
    const d = initDifficulty(rating);
    return {
      stability: s, difficulty: d, reps: 1,
      lapses: rating === 1 ? 1 : 0,
      interval_days: rating === 1 ? 0 : intervalFor(s, retention),
    };
  }
  const r = retrievability(elapsedDays, state.stability);
  const d = nextDifficulty(state.difficulty, rating);
  if (rating === 1) {
    const s = nextForgetStability(state.difficulty, state.stability, r);
    return { stability: s, difficulty: d, reps: state.reps + 1,
             lapses: state.lapses + 1, interval_days: 0 };
  }
  const s = nextRecallStability(state.difficulty, state.stability, r, rating);
  return { stability: s, difficulty: d, reps: state.reps + 1,
           lapses: state.lapses, interval_days: intervalFor(s, retention) };
}
