import json
import random

import pytest

from backend.live.detector import Detector
from backend.live.listener import FootStream
from backend.live.model import StubModel
from sensors.tools.fake_foot import SyntheticFoot

CONFIG = {"thresholds": {"touch": 0.5, "turn": 0.5, "ground_shot": 0.5, "volley": 0.7}, "refractory_ms": 300}


class Says:
    def __init__(self, action, confidence=0.9):
        self.result = {"action": action, "confidence": confidence, "power": None}

    def predict(self, window, foot):
        return self.result


@pytest.mark.parametrize("action, confidence, sent", [
    ("idle", 1.0, False), ("run", 1.0, False), ("touch", 0.6, True), ("volley", 0.6, False), ("volley", 0.8, True)])
def test_only_confident_real_actions_are_sent(action, confidence, sent):
    assert (Detector(Says(action, confidence), CONFIG).detect("window", "R", 1.0) is not None) == sent


def test_pause_after_an_action():
    d = Detector(Says("touch"), CONFIG)
    hits = [t for t in (1.0, 1.05, 1.25, 1.35, 1.4) if d.detect("window", "R", t)]
    assert hits == [1.0, 1.35]


def test_each_fake_kick_is_detected_once():
    foot, stream, detector = SyntheticFoot("R", 2, random.Random(1)), FootStream(), Detector(StubModel(), CONFIG)
    kicks, hits = [], []
    for i in range(1200):                      # one minute
        was_kicking, since = foot.kick_t, foot.t_since_kick
        packet = json.loads(foot.next_packet())
        in_time = i < 1190                     # later kicks don't fully arrive before the data ends
        if in_time and was_kicking is None and (foot.kick_t is not None or foot.t_since_kick < since):
            kicks.append(i * 0.05)
        stream.add(packet["seq"], packet["samples"], i * 0.05)
        hit = detector.detect(stream.window(), "R", i * 0.05)
        if hit:
            hits.append(hit["at"])
    assert len(kicks) > 20 and len(hits) == len(kicks)
    assert all(abs(h - k) < 0.2 for h, k in zip(hits, kicks))
