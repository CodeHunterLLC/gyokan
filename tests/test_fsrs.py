"""FSRS-4.5: algorithm properties + exact Python↔JS parity."""
import json
import os
import subprocess
import tempfile
from pathlib import Path

import pytest

from parallel_reader.srs.fsrs import (CardState, interval_for, retrievability,
                                      review)

ROOT = Path(__file__).resolve().parent.parent
FSRS_JS = (ROOT / "pwa" / "src" / "srs" / "fsrs.js").as_uri()


# --- algorithm properties -------------------------------------------------

def test_new_card_initial_states():
    for rating in (1, 2, 3, 4):
        st = review(None, rating)
        assert st.reps == 1
        assert 1.0 <= st.difficulty <= 10.0
        assert st.stability > 0
    assert review(None, 1).interval_days == 0      # Again: due now
    assert review(None, 4).interval_days >= review(None, 3).interval_days
    assert review(None, 1).lapses == 1


def test_difficulty_ordering_easy_easier_than_again():
    assert review(None, 4).difficulty < review(None, 3).difficulty \
        < review(None, 2).difficulty < review(None, 1).difficulty


def test_success_grows_stability_failure_shrinks():
    st = review(None, 3)
    grown = review(st, 3, elapsed_days=st.interval_days)
    assert grown.stability > st.stability
    shrunk = review(st, 1, elapsed_days=st.interval_days)
    assert shrunk.stability <= st.stability
    assert shrunk.interval_days == 0 and shrunk.lapses == 1


def test_interval_grows_over_successful_history():
    st = review(None, 3)
    intervals = [st.interval_days]
    for _ in range(6):
        st = review(st, 3, elapsed_days=st.interval_days)
        intervals.append(st.interval_days)
    assert intervals == sorted(intervals)
    assert intervals[-1] > intervals[0]


def test_retrievability_decays_and_interval_targets_retention():
    assert retrievability(0, 5.0) == pytest.approx(1.0)
    assert retrievability(5.0, 5.0) < retrievability(1.0, 5.0)
    s = 17.3
    days = interval_for(s, 0.9)
    assert retrievability(days, s) == pytest.approx(0.9, abs=0.02)


def test_higher_retention_means_shorter_intervals():
    assert interval_for(20.0, 0.95) < interval_for(20.0, 0.9) \
        < interval_for(20.0, 0.8)


def test_hard_easy_multipliers():
    st = review(None, 3)
    e = st.interval_days
    hard = review(st, 2, elapsed_days=e)
    good = review(st, 3, elapsed_days=e)
    easy = review(st, 4, elapsed_days=e)
    assert hard.stability < good.stability < easy.stability


def test_bad_rating_rejected():
    with pytest.raises(ValueError):
        review(None, 5)


# --- Python ↔ JS parity ----------------------------------------------------

def test_js_python_parity_over_grid():
    cases = []
    for rating in (1, 2, 3, 4):
        cases.append({"state": None, "rating": rating, "elapsed": 0})
    for s in (0.5, 2.0, 13.8, 88.0):
        for d in (1.0, 4.9, 7.3, 10.0):
            for rating in (1, 2, 3, 4):
                for elapsed in (0, 1, 7, 30.5, 365):
                    cases.append({"state": {"stability": s, "difficulty": d,
                                            "reps": 3, "lapses": 1,
                                            "interval_days": 10},
                                  "rating": rating, "elapsed": elapsed})
    script = f"""
import {{ review }} from {json.dumps(FSRS_JS)};
const cases = {json.dumps(cases)};
console.log(JSON.stringify(cases.map((c) =>
  review(c.state, c.rating, c.elapsed))));
"""
    # The full grid is too large for `node -e` on Windows (command-line length
    # limit, WinError 206); run it from a temp module file instead.
    with tempfile.NamedTemporaryFile("w", suffix=".mjs", delete=False,
                                     encoding="utf-8") as fh:
        fh.write(script)
        script_path = fh.name
    try:
        res = subprocess.run(["node", script_path],
                             capture_output=True, text=True, encoding="utf-8",
                             timeout=60)
    finally:
        os.unlink(script_path)
    assert res.returncode == 0, res.stderr
    js_results = json.loads(res.stdout)
    assert len(js_results) == len(cases)
    for case, js in zip(cases, js_results):
        st = None
        if case["state"]:
            st = CardState(**case["state"])
        py = review(st, case["rating"], case["elapsed"])
        assert js["stability"] == pytest.approx(py.stability, rel=1e-12), case
        assert js["difficulty"] == pytest.approx(py.difficulty, rel=1e-12), case
        assert js["interval_days"] == py.interval_days, case
        assert js["reps"] == py.reps and js["lapses"] == py.lapses, case
