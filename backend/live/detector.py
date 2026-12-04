"""Turn a prediction every 50 ms into one action per real movement."""
import json

from backend.live.model import ROOT

ACTIONS = ("touch", "turn", "ground_shot", "volley")   # idle and run are never sent
CONFIG = ROOT / "ml" / "live_config.json"              # P2 tunes the thresholds here
DELAY_S = 0.115   # P2 measured: the model reports an action about this long after it happens


def load_config():
    if CONFIG.exists():
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    return {"thresholds": dict.fromkeys(ACTIONS, 0.5), "refractory_ms": 300}


class Detector:
    def __init__(self, model, config=None):
        config = config or load_config()
        self.model = model
        self.thresholds = config["thresholds"]
        self.pause_s = config["refractory_ms"] / 1000
        self.quiet_until = 0.0

    def detect(self, window, foot, now):
        """Returns the new action, or None. "at" is when it happened, on the same clock as now."""
        if window is None or now < self.quiet_until:
            return None
        result = self.model.predict(window, foot)
        action = result["action"]
        if action not in ACTIONS or result["confidence"] < self.thresholds[action]:
            return None
        self.quiet_until = now + self.pause_s   # the same kick stays in view for 400 ms
        return {"at": now - DELAY_S, "foot": foot, "action": action,
                "confidence": round(result["confidence"], 2), "power": result["power"]}
