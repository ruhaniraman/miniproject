"""
action_model.py - the classifier as the backend uses it (CLAUDE.md interface 2).

    from ml.action_model import ActionModel
    model = ActionModel.load("ml/model.joblib")
    model.predict(window, "R")   # window: numpy (200, 6) = ax, ay, az, gx, gy, gz
    # -> {"action": "volley", "confidence": 0.91, "power": 74}
    model.predict(window, "R", level="beginner")   # power scale: beginner | intermediate
                                                   # (default) | advanced; see power.py

  python ml/action_model.py      # time it on this laptop
"""
import warnings
from pathlib import Path

import joblib
import numpy as np

try:                                # imported as ml.action_model (backend)
    from .features import FEATURE_NAMES, extract
    from .power import DEFAULT_LEVEL, SHOTS, level_calibration, power_score
except ImportError:                 # run from inside ml/
    from features import FEATURE_NAMES, extract
    from power import DEFAULT_LEVEL, SHOTS, level_calibration, power_score

SHAPE = (200, 6)


class ActionModel:
    def __init__(self, bundle):
        if list(bundle["features"]) != list(FEATURE_NAMES):
            raise ValueError("model.joblib was trained with different features: "
                             "run python ml/train.py again")
        self.forest = bundle["model"]
        # predict_proba() on the forest spends most of its time on per-tree checks and
        # threading, so use the fitted trees directly. Same result (tested), much faster.
        self.trees = [t.tree_ for t in self.forest.estimators_]
        self.fitted_power = bundle["power"]     # reference only: predict uses the levels
        self.classes = [str(c) for c in self.forest.classes_]
        self.info = {k: v for k, v in bundle.items() if k not in ("model", "features")}

    @classmethod
    def load(cls, path="model.joblib"):
        path = Path(path)
        if not path.exists():       # "model.joblib" also works from any working directory
            path = Path(__file__).resolve().parent / path.name
        with warnings.catch_warnings():
            # a different scikit-learn version must fail loudly, not predict differently
            from sklearn.exceptions import InconsistentVersionWarning
            warnings.simplefilter("error", InconsistentVersionWarning)
            return cls(joblib.load(path))

    def probabilities(self, w):
        x = extract(w)[None, :].astype(np.float32)
        return sum(t.predict(x)[0] for t in self.trees) / len(self.trees)

    def predict(self, window, foot="R", level=DEFAULT_LEVEL):
        """foot is accepted for the contract; only a right-leg sensor exists.
        level only changes power, never the action or confidence."""
        cal = level_calibration(level)        # unknown level fails on every call, not just shots
        w = np.asarray(window, dtype=float)
        if w.shape != SHAPE:
            raise ValueError(f"window must be {SHAPE}, got {w.shape}")
        if not np.isfinite(w).all():
            raise ValueError("window contains NaN or infinity")
        p = self.probabilities(w)
        i = int(p.argmax())
        action = self.classes[i]
        power = power_score(w, cal) if action in SHOTS else None
        return {"action": action, "confidence": float(p[i]), "power": power}


def main():
    import time
    from dataset import build

    model = ActionModel.load("ml/model.joblib")
    _, windows = build()
    rng = np.random.default_rng(0)
    picks = [windows[i].data for i in rng.integers(len(windows), size=1000)]
    model.predict(picks[0], "R")
    ms = []
    for w in picks:
        t = time.perf_counter()
        model.predict(w, "R")
        ms.append((time.perf_counter() - t) * 1000)
    same = max(np.abs(model.probabilities(w.data) - model.forest.predict_proba(
        extract(w.data)[None, :])[0]).max() for w in windows)
    print(f"largest difference from scikit-learn predict_proba: {same:.1e}")
    print(f"1000 predictions: median {np.median(ms):.2f} ms, p99 {np.percentile(ms, 99):.2f} ms, "
          f"max {max(ms):.2f} ms (limit 10 ms)")


if __name__ == "__main__":
    main()
