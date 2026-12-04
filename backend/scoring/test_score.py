import json
from pathlib import Path

import pytest

from backend.scenarios.validate import validate
from backend.scoring.score import score_attempt

DATA = Path(__file__).parents[1] / "scenarios" / "data"
SCENARIOS = {n: json.loads((DATA / f"{n}.json").read_text(encoding="utf-8"))
             for n in ("messi_gvardiol", "mbappe_volley")}
MESSI, VOLLEY = SCENARIOS["messi_gvardiol"], SCENARIOS["mbappe_volley"]


def act(t, action, power=None, foot="R"):
    return {"t": t, "foot": foot, "action": action, "confidence": 0.9, "power": power}


def copy_pro(scenario, late=0.0, power=90):
    return [act(a["t"] + late, a["action"], power if a["action"] in ("volley", "ground_shot") else None)
            for a in scenario["pro_actions"]]


@pytest.mark.parametrize("scenario", SCENARIOS.values(), ids=SCENARIOS)
def test_perfect_empty_and_valid(scenario):
    assert validate(scenario) == []
    assert score_attempt(scenario, copy_pro(scenario))["total"] == 100
    assert score_attempt(scenario, [])["total"] == 0


def test_late_volley_is_partial():
    on_time, late, too_late = (score_attempt(VOLLEY, copy_pro(VOLLEY, s))["total"] for s in (0, 1.5, 4))
    assert on_time > late > too_late == 0


def test_wrong_action_scores_nothing():
    assert score_attempt(VOLLEY, [act(6.4, "turn")])["total"] == 0


def test_wrong_shot_type_gets_half():
    assert score_attempt(VOLLEY, [act(6.4, "ground_shot", 90)])["total"] == 50
    both = [act(6.3, "ground_shot", 90), act(6.4, "volley", 90)]
    assert score_attempt(VOLLEY, both)["total"] > 50  # the real volley is the one that counts


def test_weak_shot_only_loses_power():
    result = score_attempt(VOLLEY, copy_pro(VOLLEY, power=40))["breakdown"]
    assert result == {"sequence": 50, "timing": 30, "power": 10}


def test_missing_power_does_not_crash():
    assert score_attempt(VOLLEY, copy_pro(VOLLEY, power=None))["breakdown"]["power"] == 0


def test_foot_is_ignored():
    left = [{**a, "foot": "L"} for a in copy_pro(MESSI)]
    assert score_attempt(MESSI, left) == score_attempt(MESSI, copy_pro(MESSI))


def test_extra_touches_are_free_but_spamming_kicks_is_not():
    touches = [act(t, "touch") for t in (3, 4, 5)]
    spam = [act(t, "volley", 90) for t in (4, 5, 6, 7, 8)]
    assert score_attempt(MESSI, copy_pro(MESSI) + touches)["total"] == 100
    assert score_attempt(VOLLEY, spam)["total"] < 80


def test_missing_a_turn_is_partial():
    actions = copy_pro(MESSI)
    del actions[1]
    assert 50 < score_attempt(MESSI, actions)["total"] < 100


def test_order_matters():
    wrong_order = [act(8.5, "ground_shot", 90), act(10.2, "turn"), act(12.9, "touch")]
    assert score_attempt(MESSI, wrong_order)["total"] < 50


def test_breakdown_sums_to_total():
    for late in (0, 0.7, 1.3, 2.2):
        result = score_attempt(MESSI, copy_pro(MESSI, late, 33))
        assert sum(result["breakdown"].values()) == result["total"]
