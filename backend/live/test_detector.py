import json
import random

import pytest

from backend.live.detector import Detector
from backend.live.listener import FootStream
from backend.live.model import StubModel
from backend.live.session import Session
from sensors.tools.fake_foot import SyntheticFoot

CONFIG = {"thresholds": {"touch": 0.5, "turn": 0.5, "ground_shot": 0.5, "volley": 0.7}}


class Says:
    def __init__(self, action, confidence=0.9):
        self.result = {"action": action, "confidence": confidence, "power": None}

    def predict(self, window, foot, level):
        self.level = level
        return self.result


@pytest.mark.parametrize("action, confidence, sent", [
    ("idle", 1.0, False), ("run", 1.0, False), ("touch", 0.6, True), ("volley", 0.6, False), ("volley", 0.8, True)])
def test_only_confident_real_actions_are_sent(action, confidence, sent):
    assert (Detector(Says(action, confidence), CONFIG).detect("window", "R", 1.0) is not None) == sent


def test_level_reaches_the_model():
    model = Says("volley")
    Detector(model, CONFIG).detect("window", "R", 1.0, "beginner")
    assert model.level == "beginner"


def test_each_fake_kick_becomes_one_action():
    foot, stream, detector = SyntheticFoot("R", 2, random.Random(1)), FootStream(), Detector(StubModel(), CONFIG)
    session = Session(lambda message: None, None)
    session.state = "attempt"                   # started at 0
    kicks, detections = [], 0
    for i in range(1200):                      # one minute
        was_kicking, since = foot.kick_t, foot.t_since_kick
        packet = json.loads(foot.next_packet())
        in_time = i < 1190                     # later kicks don't fully arrive before the data ends
        if in_time and was_kicking is None and (foot.kick_t is not None or foot.t_since_kick < since):
            kicks.append(i * 0.05)
        stream.add(packet["seq"], packet["samples"], i * 0.05)
        hit = detector.detect(stream.window(), "R", i * 0.05)
        if hit:
            detections += 1
            session.add_action(hit)
    hits = [a["t"] for a in session.actions]
    assert detections > len(kicks)             # so this really tests the merging
    assert len(kicks) > 20 and len(hits) == len(kicks)
    assert all(abs(h - k) < 0.2 for h, k in zip(hits, kicks))
