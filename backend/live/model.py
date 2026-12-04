"""Pick the action model: P2's real one if it is there, otherwise a simple stand-in."""
import importlib
import logging
from pathlib import Path

import numpy as np

ROOT = Path(__file__).parents[2]
MODEL_FILES = [ROOT / "ml" / "model.joblib", ROOT / "model.joblib"]


class StubModel:
    """Same interface as P2's ActionModel (shared contract, section 2), using fixed thresholds."""

    def predict(self, window, foot):
        accel = np.linalg.norm(window[:, :3], axis=1).max()   # hardest hit, in g (standing still = 1)
        twist = np.abs(window[:, 5]).max()                    # fastest spin around Z, in deg/s
        if accel > 6:
            action = "volley" if accel > 10 else "ground_shot"
            return {"action": action, "confidence": 0.9, "power": min(100, round(accel / 16 * 100))}
        action = "turn" if twist > 400 else "touch" if accel > 3 else "idle"
        return {"action": action, "confidence": 0.9, "power": None}


def load_model():
    """Returns (model, name). The name is shown in /health so we know which one is running."""
    path = next((p for p in MODEL_FILES if p.exists()), None)
    if path is None or not (ROOT / "ml" / "action_model.py").exists():
        return StubModel(), "stub"
    try:
        model = importlib.import_module("ml.action_model").ActionModel.load(str(path))
        result = model.predict(np.zeros((200, 6)), "R")       # fail now, not in the middle of a demo
        if not {"action", "confidence", "power"} <= result.keys():
            raise ValueError(f"unexpected prediction {result}")
        return model, "ml"
    except Exception as e:
        logging.exception("P2's model is there but does not work, so using the stub")
        return StubModel(), f"stub (ml model failed: {e})"
