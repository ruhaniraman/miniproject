"""Keep only the confident actions from the model.

One kick is detected several times in a row; session.py merges those into one action.
"""
import json

from backend.live.model import DEFAULT_LEVEL, ROOT

ACTIONS = ("touch", "turn", "ground_shot", "volley")   # idle and run are never sent
CONFIG = ROOT / "ml" / "live_config.json"              # P2 tunes the thresholds here
DELAY_S = 0.115   # P2 measured: the model reports an action about this long after it happens


def load_config():
    if CONFIG.exists():
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    return {"thresholds": dict.fromkeys(ACTIONS, 0.5)}


class Detector:
    def __init__(self, model, config=None):
        config = config or load_config()
        self.model = model
        self.thresholds = config["thresholds"]

    def detect(self, window, foot, now, level=DEFAULT_LEVEL):
        """Returns the detected action, or None. "at" is when it happened, on the same clock as now."""
        if window is None:
            return None
        result = self.model.predict(window, foot, level=level)
        action = result["action"]
        if action not in ACTIONS or result["confidence"] < self.thresholds[action]:
            return None
        return {"at": now - DELAY_S, "foot": foot, "action": action,
                "confidence": round(result["confidence"], 2), "power": result["power"]}
