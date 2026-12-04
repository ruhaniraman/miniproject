"""
test_power_levels.py - power levels (beginner / intermediate / advanced).

  python ml/test_power_levels.py     # no pytest needed; pytest also finds these tests
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from action_model import ActionModel                                   # noqa: E402
from dataset import build                                              # noqa: E402
from power import (DEFAULT_LEVEL, LEVELS, SHOTS, level_calibration,   # noqa: E402
                   power_score, swing_speed)

MODEL = ActionModel.load("model.joblib")
_, WINDOWS = build()
SHOT_WINDOWS = [w.data for w in WINDOWS if w.label in SHOTS]


def score_at_speed(speed, level):
    """power for a made-up swing speed, through the same straight line power_score uses."""
    cal = level_calibration(level)
    if speed < cal["low_speed"]:
        return int(round(10 * max(speed, 0) / cal["low_speed"]))
    frac = (speed - cal["low_speed"]) / (cal["high_speed"] - cal["low_speed"])
    return int(np.clip(round(10 + frac * 85), 0, 100))


def test_agreed_numbers():
    assert LEVELS == ["beginner", "intermediate", "advanced"]
    assert DEFAULT_LEVEL == "intermediate"
    for level, high in [("beginner", 900), ("intermediate", 1100), ("advanced", 1300)]:
        cal = level_calibration(level)
        assert (cal["low_speed"], cal["high_speed"]) == (500, high)
        assert score_at_speed(500, level) == 10
        assert score_at_speed(high, level) == 95


def test_easier_level_never_scores_lower():
    for speed in range(0, 2001, 10):
        b, i, a = (score_at_speed(speed, lv) for lv in LEVELS)
        assert b >= i >= a, speed
    assert all(score_at_speed(s, "beginner") <= score_at_speed(s + 10, "beginner")
               for s in range(0, 2000, 10))


def test_unknown_level_fails():
    w = SHOT_WINDOWS[0]
    for bad in ["expert", "Beginner", "", None]:
        try:
            MODEL.predict(w, "R", level=bad)
        except ValueError:
            continue
        raise AssertionError(f"level {bad!r} was accepted")


def test_default_is_intermediate_and_old_call_still_works():
    for w in SHOT_WINDOWS[:50]:
        assert MODEL.predict(w, "R") == MODEL.predict(w, "R", level="intermediate")


def test_level_changes_power_only():
    for w in SHOT_WINDOWS[:100]:
        r = {lv: MODEL.predict(w, "R", level=lv) for lv in LEVELS}
        assert len({(x["action"], x["confidence"]) for x in r.values()}) == 1
        if r["beginner"]["power"] is None:
            assert all(x["power"] is None for x in r.values())
            continue
        # same kick: easier level never scores lower
        assert r["beginner"]["power"] >= r["intermediate"]["power"] >= r["advanced"]["power"]


def test_power_matches_power_score():
    for w in SHOT_WINDOWS[:100]:
        for lv in LEVELS:
            r = MODEL.predict(w, "R", level=lv)
            if r["power"] is not None:
                assert r["power"] == power_score(w, level_calibration(lv))
                assert 0 <= r["power"] <= 100


def test_non_shots_have_no_power():
    for w in [w.data for w in WINDOWS if w.label in ("idle", "turn")][:100]:
        for lv in LEVELS:
            r = MODEL.predict(w, "R", level=lv)
            if r["action"] not in SHOTS:
                assert r["power"] is None


def test_hardest_kicks_reach_full_marks_at_matching_level():
    """The agreement: each person's hardest volleys reach P4's full marks (80) at their level."""
    match = {"elsa": "beginner", "eesha": "beginner", "ruhani": "intermediate",
             "manosh": "advanced"}
    for person, level in match.items():
        speeds = [swing_speed(w.data) for w in WINDOWS
                  if w.person == person and w.label == "volley"]
        if not speeds:
            continue
        assert score_at_speed(np.percentile(speeds, 95), level) >= 80, person


if __name__ == "__main__":
    tests = [f for n, f in sorted(globals().items()) if n.startswith("test_")]
    for f in tests:
        f()
        print(f"ok   {f.__name__}")
    print(f"{len(tests)} passed")
