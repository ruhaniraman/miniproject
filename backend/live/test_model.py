import sys

import numpy as np
import pytest

from backend.live import model as m

GOOD = """
class ActionModel:
    @classmethod
    def load(cls, path): return cls()
    def predict(self, window, foot, level): return {"action": "run", "confidence": 1.0, "power": None}
"""


def window(accel=0.0, twist=0.0):
    w = np.zeros((200, 6))
    w[:, 2] = 1            # gravity
    w[100, 0], w[100, 5] = accel, twist
    return w


@pytest.mark.parametrize("w, action", [
    (window(), "idle"), (window(accel=4), "touch"), (window(twist=-600), "turn"),
    (window(accel=8), "ground_shot"), (window(accel=13), "volley")])
def test_stub_actions(w, action):
    result = m.StubModel().predict(w, "R")
    assert result["action"] == action
    assert (result["power"] is not None) == (action in ("ground_shot", "volley"))


@pytest.fixture
def project(tmp_path, monkeypatch):
    """An empty project folder, so these tests don't depend on P2's real files."""
    monkeypatch.setattr(m, "ROOT", tmp_path)
    monkeypatch.setattr(m, "MODEL_FILES", [tmp_path / "ml" / "model.joblib"])
    monkeypatch.syspath_prepend(str(tmp_path))
    for name in ("ml", "ml.action_model"):
        monkeypatch.delitem(sys.modules, name, raising=False)
    monkeypatch.delenv("ACTION_MODEL", raising=False)
    (tmp_path / "ml").mkdir()
    (tmp_path / "ml" / "__init__.py").touch()   # otherwise Python prefers the real ml package
    yield tmp_path
    for name in ("ml", "ml.action_model"):
        sys.modules.pop(name, None)


def test_no_ml_files_uses_stub(project):
    assert m.load_model()[1] == "stub"


def test_stub_can_be_forced(project, monkeypatch):
    (project / "ml" / "action_model.py").write_text(GOOD)
    (project / "ml" / "model.joblib").touch()
    monkeypatch.setenv("ACTION_MODEL", "stub")
    assert m.load_model()[1] == "stub (forced)"


@pytest.mark.parametrize("code, expected", [(GOOD, "ml"), ("import missing_package", "stub (ml model failed")])
def test_switches_to_ml_and_survives_a_broken_one(project, code, expected):
    (project / "ml" / "action_model.py").write_text(code)
    (project / "ml" / "model.joblib").touch()
    assert m.load_model()[1].startswith(expected)
