"""Pick the action model: P2's real one if it is there, otherwise a simple stand-in.

Set the environment variable ACTION_MODEL=stub when using fake_foot.py: its made-up kicks
don't look like a real leg, so the real model correctly calls them idle.
"""
import importlib
import logging
import os
from pathlib import Path
from typing import Literal

import numpy as np

ROOT = Path(__file__).parents[2]
Level = Literal["beginner", "intermediate", "advanced"]   # how hard you must kick for full power
DEFAULT_LEVEL = "intermediate"
MODEL_FILES = [ROOT / "ml" / "model.joblib", ROOT / "model.joblib"]


def peak_in_middle(values):
    """The largest value, or 0 if it isn't in the middle 100 ms of the window."""
    i = values.argmax()
    return values[i] if 75 <= i < 125 else 0


class StubModel:
    """Same interface as P2's ActionModel (shared contract, section 2), using fixed thresholds."""

    def predict(self, window, foot, level=DEFAULT_LEVEL):   # its power is made up, so level changes nothing
        # Only react while the peak is mid-window, when the whole movement has arrived.
        accel = peak_in_middle(np.linalg.norm(window[:, :3], axis=1))  # in g (standing still = 1)
        twist = peak_in_middle(np.abs(window[:, 5]))                   # spin around Z, in deg/s
        if accel > 6:
            action = "volley" if accel > 10 else "ground_shot"
            return {"action": action, "confidence": 0.9, "power": min(100, round(accel / 16 * 100))}
        action = "turn" if twist > 400 else "touch" if accel > 3 else "idle"
        return {"action": action, "confidence": 0.9, "power": None}


def load_model():
    """Returns (model, name). The name is shown in /health so we know which one is running."""
    if os.environ.get("ACTION_MODEL") == "stub":
        return StubModel(), "stub (forced)"
    path = next((p for p in MODEL_FILES if p.exists()), None)
    if path is None or not (ROOT / "ml" / "action_model.py").exists():
        return StubModel(), "stub"
    try:
        model = importlib.import_module("ml.action_model").ActionModel.load(str(path))
        result = model.predict(np.zeros((200, 6)), "R", level=DEFAULT_LEVEL)  # fail now, not in the middle of a demo
        if not {"action", "confidence", "power"} <= result.keys():
            raise ValueError(f"unexpected prediction {result}")
        return model, "ml"
    except Exception as e:
        logging.exception("P2's model is there but does not work, so using the stub")
        return StubModel(), f"stub (ml model failed: {e})"
