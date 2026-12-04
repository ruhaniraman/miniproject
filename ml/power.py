"""
power.py - kick power 0-100 from how fast the leg turns during the swing.

  python ml/power.py              # report using the calibration saved in model.joblib

Straight line through two points: the 5th percentile of recorded shots scores 10 and the
95th scores 95, limited to 0-100. train.py fits it and saves it in the model file.
"""
import numpy as np

try:                                # as a package (backend)
    from .features import SMOOTH, swing_phases
except ImportError:                 # run from inside ml/
    from features import SMOOTH, swing_phases

SHOTS = ["ground_shot", "volley"]
LOW_PCT, HIGH_PCT, LOW_SCORE, HIGH_SCORE = 5, 95, 10, 95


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
    frac = (swing_speed(window) - cal["low_speed"]) / (cal["high_speed"] - cal["low_speed"])
    return int(np.clip(round(cal["low_score"] + frac * (cal["high_score"] - cal["low_score"])),
                       0, 100))


def main():
    import joblib
    from pathlib import Path
    from dataset import HALF, build

    cal = joblib.load(Path(__file__).resolve().parent / "model.joblib")["power"]
    print("calibration:", cal)
    recs, windows = build()
    by_name = {r.name: r for r in recs}
    for label in SHOTS:
        mine = [w for w in windows if w.label == label]
        print(f"{label:12s} scores: {sorted(power_score(w.data, cal) for w in mine)}")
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
