"""
power.py - kick power 0-100 from how fast the leg turns during the swing.

  python ml/power.py              # report using the calibration saved in model.joblib

Straight line through two points, limited to 0-100. The player picks a level, which sets
the speed that scores 95 (agreed 4 December 2026, from 4 people's recorded shots):

  level          power 10    power 95    matches
  beginner       500 deg/s    900 deg/s  elsa / eesha's hardest kicks
  intermediate   500 deg/s   1100 deg/s  ruhani's hardest kicks (the default)
  advanced       500 deg/s   1300 deg/s  manosh's hardest kicks

train.py still fits a scale over all shots (5th percentile = 10, 95th = 95) and saves it in
model.joblib, but only as a reference for choosing these numbers: predict uses the levels.
"""
import numpy as np

try:                                # as a package (backend)
    from .features import SMOOTH, swing_phases
except ImportError:                 # run from inside ml/
    from features import SMOOTH, swing_phases

SHOTS = ["ground_shot", "volley"]
LOW_PCT, HIGH_PCT, LOW_SCORE, HIGH_SCORE = 5, 95, 10, 95

LEVEL_LOW_SPEED = 500.0                                   # deg/s that scores 10, every level
LEVEL_HIGH_SPEED = {"beginner": 900.0, "intermediate": 1100.0, "advanced": 1300.0}
DEFAULT_LEVEL = "intermediate"
LEVELS = list(LEVEL_HIGH_SPEED)


def level_calibration(level=DEFAULT_LEVEL):
    """'beginner' | 'intermediate' | 'advanced' -> calibration dict for power_score."""
    if level not in LEVEL_HIGH_SPEED:
        raise ValueError(f"level must be one of {LEVELS}, got {level!r}")
    return {"low_speed": LEVEL_LOW_SPEED, "high_speed": LEVEL_HIGH_SPEED[level],
            "low_score": LOW_SCORE, "high_score": HIGH_SCORE}


def swing_speed(window):
    """Peak gyro magnitude (deg/s) inside the forward swing + follow-through only, so a
    foot landing elsewhere in the window can't count. Smoothed (22 ms) against spikes."""
    w = np.asarray(window, dtype=float)
    mag = np.convolve(np.sqrt((w[:, 3:] ** 2).sum(1)), SMOOTH, mode="same")
    _, start, _, end = swing_phases(w[:, 5])
    return float(mag[start:end].max()) if end > start else 0.0


def fit_power(windows):
    """windows: recorded shot windows -> the dict stored in model.joblib."""
    speeds = np.array([swing_speed(w) for w in windows])
    lo, hi = np.percentile(speeds, [LOW_PCT, HIGH_PCT])
    if hi - lo < 1:
        raise ValueError("shots are all equally fast: cannot calibrate power")
    return {"low_speed": float(lo), "high_speed": float(hi),
            "low_score": LOW_SCORE, "high_score": HIGH_SCORE, "n_shots": len(speeds)}


def power_score(window, cal):
    speed = swing_speed(window)
    if speed < cal["low_speed"]:
        # below the low point every level shares one line (0 at rest), so an easier
        # level can never score a weak kick lower than a harder level does
        return int(round(cal["low_score"] * max(speed, 0.0) / cal["low_speed"]))
    frac = (speed - cal["low_speed"]) / (cal["high_speed"] - cal["low_speed"])
    return int(np.clip(round(cal["low_score"] + frac * (cal["high_score"] - cal["low_score"])),
                       0, 100))


def main():
    import joblib
    from pathlib import Path
    from dataset import HALF, build

    fitted = joblib.load(Path(__file__).resolve().parent / "model.joblib")["power"]
    print("fitted over all shots (reference only):", fitted)
    recs, windows = build()
    by_name = {r.name: r for r in recs}
    people = sorted({w.person for w in windows})
    print("\nmedian / best power per person and level")
    for level in LEVELS:
        cal = level_calibration(level)
        cells = []
        for p in people:
            for label in SHOTS:
                s = [power_score(w.data, cal) for w in windows
                     if w.person == p and w.label == label]
                if s:
                    cells.append(f"{p} {label[0]} {int(np.median(s))}/{max(s)}")
        print(f"  {level:12s} " + "  ".join(cells))
    cal = level_calibration()
    moved = []
    for w in windows:
        if w.label in SHOTS:
            d = by_name[w.recording].data
            s0 = power_score(w.data, cal)
            for s in range(-12, 13, 4):
                a = w.centre + s - HALF
                moved.append(abs(power_score(d[a:a + 2 * HALF], cal) - s0))
    print(f"score change when the window moves up to 25 ms: max {max(moved)}, "
          f"mean {np.mean(moved):.2f} points")


if __name__ == "__main__":
    main()
