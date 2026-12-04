"""Coaching tips after an attempt: what cost the most points, and how to fix it.

Uses the scoring code's own matching, so the tips always agree with the score.
"""
from backend.scoring.score import EXTRA_COST, FULL_POWER, PERFECT_S, POWER, SEQUENCE, TIMING, _match, _timing

MAX_TIPS = 3
NAMES = {"touch": "touch", "turn": "turn", "ground_shot": "ground shot", "volley": "volley"}
HOW_TO = {
    "touch": "Tap the ball clearly with your right foot.",
    "turn": "Make it one quick, sharp turn.",
    "ground_shot": "Swing your right leg through the ball.",
    "volley": "Hit the ball in the air with a full swing of your right leg.",
}


def _name(action, pro):
    """'volley', or 'second turn' when the pro does more than one."""
    same = [a for a in pro if a["action"] == action["action"]]
    name = NAMES[action["action"]]
    if len(same) == 1:
        return name
    order = ("first", "second", "third", "fourth", "fifth")
    return f"{order[min(same.index(action), 4)]} {name}"


def get_tips(scenario, user_actions):
    if not user_actions:
        return ["We didn't detect any moves. Check the sensor is on your right leg, then move on each cue."]
    pro = sorted(scenario["pro_actions"], key=lambda a: a["t"])
    user = sorted(user_actions, key=lambda a: a["t"])
    credit, _, matched = _match(pro, user)
    shots = sum(a["action"] in FULL_POWER for a in pro)
    tips = []                                     # (points lost, tip)

    for p in pro:
        name, is_shot = _name(p, pro), p["action"] in FULL_POWER
        worth = (SEQUENCE + TIMING) / len(pro) + (POWER / shots if is_shot else 0)
        found = next(((u, c) for q, u, c in matched if q is p), None)
        if not found:
            tips.append((worth, f"We didn't detect your {name} around {p['t']:.1f} s. {HOW_TO[p['action']]}"))
            continue
        u, share = found
        if share < 1:
            tips.append((worth * (1 - share), f"Your {name} looked like a {NAMES[u['action']]}. {HOW_TO[p['action']]}"))
        late = u["t"] - p["t"]
        if abs(late) > PERFECT_S:
            advice = "late. Start moving as soon as you hear the cue." if late > 0 else \
                "early. Wait a moment after the cue."
            tips.append((TIMING / len(pro) * share * (1 - _timing(abs(late))),
                         f"Your {name} was {abs(late):.1f} s {advice}"))
        power, needed = u.get("power") or 0, FULL_POWER.get(p["action"], 0)
        if power < needed:
            tips.append((POWER / shots * share * (1 - power / needed),
                         f"Your {name} had {power} power and needs {needed}. Swing your leg faster."))

    extras = sum(u["action"] != "touch" for u in user) - sum(u["action"] != "touch" for _, u, _ in matched)
    if extras and credit:                         # with no credit, the score is 0 anyway
        lost = SEQUENCE * credit * (1 / len(pro) - 1 / (len(pro) + EXTRA_COST * extras))
        tips.append((lost, f"You made {extras} extra turn{'s' * (extras > 1)} or shot{'s' * (extras > 1)}. "
                           "Only do the moves you hear."))

    tips.sort(key=lambda t: -t[0])
    return [text for _, text in tips[:MAX_TIPS]] or ["Great, you matched the pro!"]
