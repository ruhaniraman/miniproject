import pytest

from backend.live.tips import get_tips

VOLLEY = {"pro_actions": [{"t": 6.4, "action": "volley"}]}
MESSI = {"pro_actions": [{"t": 1.5, "action": "touch"}, {"t": 8.7, "action": "turn"},
                         {"t": 10.1, "action": "turn"}, {"t": 12.9, "action": "ground_shot"}]}


def act(t, action, power=None):
    return {"t": t, "foot": "R", "action": action, "confidence": 0.9, "power": power}


PERFECT = [act(1.5, "touch"), act(8.7, "turn"), act(10.1, "turn"), act(12.9, "ground_shot", 60)]


@pytest.mark.parametrize("scenario, actions, expected", [
    (MESSI, PERFECT, ["Great, you matched the pro!"]),
    (VOLLEY, [], ["We didn't detect any moves"]),
    (VOLLEY, [act(7.3, "volley", 90)], ["Your volley was 0.9 s late"]),
    (VOLLEY, [act(5.4, "volley", 90)], ["Your volley was 1.0 s early"]),
    (VOLLEY, [act(6.4, "volley", 55)], ["Your volley had 55 power and needs 80"]),
    (VOLLEY, [act(6.4, "volley", None)], ["Your volley had 0 power"]),
    (VOLLEY, [act(6.4, "ground_shot", 90)], ["Your volley looked like a ground shot"]),
    (VOLLEY, [act(1, "volley", 90), act(6.4, "volley", 90), act(9, "turn")], ["You made 2 extra turns or shots"]),
    (VOLLEY, [act(1, "touch")], ["We didn't detect your volley around 6.4 s"]),
    (MESSI, PERFECT[:2] + PERFECT[3:], ["We didn't detect your second turn"]),
    (MESSI, PERFECT + [act(5, "touch")], ["Great"]),                   # extra touches are free
])
def test_each_mistake_has_its_tip(scenario, actions, expected):
    tips = get_tips(scenario, actions)
    assert len(tips) == len(expected)
    assert all(tip.startswith(e) for tip, e in zip(tips, expected)), tips


def test_biggest_loss_first_and_at_most_three():
    tips = get_tips(MESSI, [act(2.4, "touch"), act(9.0, "turn"), act(12.9, "ground_shot", 10), act(15.9, "turn")])
    assert len(tips) == 3
    assert "didn't detect" in tips[0] and "power" in tips[1]
