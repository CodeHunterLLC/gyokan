"""Behavioral sanity vs the reference py-fsrs — activates after `pip install fsrs`.

VERSION NOTE (verified 2026-06): py-fsrs now implements FSRS-6 (21 weights,
sub-day learning steps, fuzzing). Ours is FSRS-4.5 (17 weights, day
granularity) by design — see docs/decisions.md. So this asserts BEHAVIORAL
agreement (monotonic growth, same ballpark once past learning steps), never
bit-equality. If magnitudes diverge wildly, consider porting FSRS-6 weights
into srs/fsrs.py AND pwa/src/srs/fsrs.js together (the parity test keeps the
two files honest)."""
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
    try:    # disable sub-day learning steps + fuzz for comparability
        sched = fsrs_lib.Scheduler(learning_steps=(), enable_fuzzing=False)
    except TypeError:
        sched = fsrs_lib.Scheduler()
    card = fsrs_lib.Card()
    now = datetime.now(timezone.utc)
    good = fsrs_lib.Rating.Good
    intervals = []
    for _ in range(n):
        try:
            card, _ = sched.review_card(card, good, review_datetime=now)
        except TypeError:
            card, _ = sched.review_card(card, good, now)
        ivl = max((card.due - now).days, 0)
        intervals.append(ivl)
        now = card.due
    return intervals


def test_both_grow_monotonically():
    ours = _ours_good_streak(6)
    theirs = _theirs_good_streak(6)
    assert ours == sorted(ours), ours
    assert theirs == sorted(theirs), theirs


def test_same_ballpark_after_learning_phase():
    ours = _ours_good_streak(6)
    theirs = _theirs_good_streak(6)
    # compare from the 3rd review on (clear of any learning-step regime),
    # generous tolerance across FSRS versions
    pairs = [(a, b) for a, b in zip(ours[2:], theirs[2:]) if b > 0]
    assert pairs, f"no comparable steps: ours={ours} theirs={theirs}"
    for a, b in pairs:
        ratio = a / b if a > b else b / a
        assert ratio < 5, (ours, theirs)
