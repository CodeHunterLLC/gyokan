"""Sanity comparison against the reference py-fsrs — activates after
`pip install fsrs`. NOTE: py-fsrs may ship newer FSRS versions (5/6) with
different default weights; this test asserts BEHAVIORAL agreement (ordering,
ballpark intervals), not bit-equality. If it fails on magnitude, consider
updating WEIGHTS in srs/fsrs.py AND pwa/src/srs/fsrs.js together (the parity
test keeps them honest)."""
import pytest

fsrs_lib = pytest.importorskip("fsrs")

from parallel_reader.srs.fsrs import review  # noqa: E402


def _ours_good_streak(n):
    st = review(None, 3)
    intervals = [st.interval_days]
    for _ in range(n - 1):
        st = review(st, 3, elapsed_days=st.interval_days)
        intervals.append(st.interval_days)
    return intervals


def _theirs_good_streak(n):
    from datetime import datetime, timezone
    sched = fsrs_lib.Scheduler() if hasattr(fsrs_lib, "Scheduler") else \
        fsrs_lib.FSRS()
    card = fsrs_lib.Card()
    now = datetime.now(timezone.utc)
    good = fsrs_lib.Rating.Good
    intervals = []
    for _ in range(n):
        card, _log = sched.review_card(card, good, now)
        ivl = (card.due - now).days
        intervals.append(max(ivl, 0))
        now = card.due
    return intervals


def test_good_streak_same_shape():
    ours = _ours_good_streak(5)
    theirs = _theirs_good_streak(5)
    assert ours == sorted(ours) and theirs == sorted(theirs)
    # ballpark: same order of magnitude at each step (≤3× off)
    for a, b in zip(ours[1:], theirs[1:]):
        if b > 0:
            assert a / b < 3 and b / a < 3, (ours, theirs)
