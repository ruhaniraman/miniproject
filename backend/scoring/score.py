"""Score one attempt against the pro (shared contract, section 4).

sequence (50): did you do the same actions in the same order?
timing   (30): how close to the pro's moment was each one?
power    (20): did you hit the shots hard enough?
"""
SEQUENCE, TIMING, POWER = 50, 30, 20
PERFECT_S = 0.4   # within this of the pro = full timing marks (covers sensor + reaction delay)
LATEST_S = 3.0    # further away than this and it does not count as the same action
EXTRA_COST = 0.5  # an unneeded turn or shot costs half an action, so spamming kicks loses
WRONG_SHOT = 0.5  # right kick, wrong shot type: half credit, as one leg sensor can confuse them
FULL_POWER = {"volley": 80, "ground_shot": 50}  # a cut-back needs less power than a volley


def _timing(gap):
    """1.0 when on time, falling in a straight line to 0.0 at LATEST_S."""
    return min(1.0, max(0.0, (LATEST_S - gap) / (LATEST_S - PERFECT_S)))


def _credit(pro_action, user_action):
    if pro_action == user_action:
        return 1.0
    return WRONG_SHOT if pro_action in FULL_POWER and user_action in FULL_POWER else 0.0


def _match(pro, user):
    """Pair up actions in order, choosing the most credit, then the best timing.

    best[i][j] = (credit, timing, matched) using the first i pro and first j user actions.
    matched = [(pro action, user action, credit), ...]
    """
    best = [[(0.0, 0.0, []) for _ in range(len(user) + 1)] for _ in range(len(pro) + 1)]
    for i, p in enumerate(pro, 1):
        for j, u in enumerate(user, 1):
            options = [best[i - 1][j], best[i][j - 1]]
            gap = abs(p["t"] - u["t"])
            credit = _credit(p["action"], u["action"])
            if credit and gap <= LATEST_S:
                total, timing, matched = best[i - 1][j - 1]
                options.append((total + credit, timing + credit * _timing(gap), matched + [(p, u, credit)]))
            best[i][j] = max(options, key=lambda o: o[:2])
    return best[-1][-1]


def score_attempt(scenario, user_actions):
    pro = sorted(scenario["pro_actions"], key=lambda a: a["t"])
    user = sorted(user_actions, key=lambda a: a["t"])
    credit, timing, matched = _match(pro, user)
    if not credit:
        return {"total": 0, "breakdown": {"sequence": 0, "timing": 0, "power": 0}}

    # Extra touches are normal dribbling, so only other extra actions are penalised.
    extras = sum(u["action"] != "touch" for u in user) - sum(u["action"] != "touch" for _, u, _ in matched)
    sequence = credit / (len(pro) + EXTRA_COST * extras)
    timing /= len(pro)
    shots = [a for a in pro if a["action"] in FULL_POWER]
    if shots:
        power = sum(c * min(1.0, max(0, u.get("power") or 0) / FULL_POWER[p["action"]])
                    for p, u, c in matched if p["action"] in FULL_POWER) / len(shots)
    else:
        power = (sequence + timing) / 2  # nothing to kick: don't cap the score at 80

    breakdown = {"sequence": round(SEQUENCE * sequence), "timing": round(TIMING * timing),
                 "power": round(POWER * power)}
    return {"total": sum(breakdown.values()), "breakdown": breakdown}
