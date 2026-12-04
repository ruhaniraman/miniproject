import asyncio

import pytest

from backend.live import session as s

SCENARIO = {"id": "test", "duration_s": 0.5, "pro_actions": [{"t": 0.2, "action": "volley", "foot": "R"}]}


def volley(at):
    return {"at": at, "foot": "R", "action": "volley", "confidence": 0.9, "power": 90}


@pytest.fixture(autouse=True)
def short_countdown(monkeypatch):
    monkeypatch.setattr(s, "COUNTDOWN_S", 0.1)


def play(scenario, during):
    """Run one attempt, calling during(session) once the attempt has started."""
    sent, saved = [], []

    async def go():
        session = s.Session(sent.append, lambda *score: saved.append(score))
        session.add_action(volley(0))                  # nobody is playing yet
        assert session.start(scenario, "Eesha")
        assert not session.start(scenario, "Too early")
        while session.state != "attempt":
            session.add_action(volley(0))              # kicking during the countdown
            await asyncio.sleep(0.01)
        during(session)
        await asyncio.gather(session.task, return_exceptions=True)
        return session

    return asyncio.run(go()), sent, saved


def test_full_attempt():
    def kick(session):
        session.add_action(volley(session.started - 0.4))    # just before GO: ignored
        session.add_action(volley(session.started + 0.2))

    session, sent, saved = play(SCENARIO, kick)
    states = [m["state"] for m in sent if m["type"] == "state"]
    assert list(dict.fromkeys(states)) == ["countdown", "attempt", "result"]
    assert [m for m in sent if m["type"] == "action"] == [
        {"type": "action", "t": 0.2, "foot": "R", "action": "volley", "confidence": 0.9, "power": 90}]
    assert sent[-1] == {"type": "score", "total": 100, "breakdown": {"sequence": 50, "timing": 30, "power": 20}}
    assert saved == [("Eesha", "test", 100, "intermediate")]


def test_doing_nothing_scores_zero():
    assert play(SCENARIO, lambda session: None)[2] == [("Eesha", "test", 0, "intermediate")]


def test_a_crash_frees_the_session():
    broken = {"id": "test", "duration_s": 0.1}               # no pro_actions, so scoring fails
    session, _, saved = play(broken, lambda session: None)
    assert session.state == "idle" and not saved


def test_seconds_count_down(monkeypatch):
    monkeypatch.setattr(s, "COUNTDOWN_S", 2)
    _, sent, _ = play({**SCENARIO, "duration_s": 1.3}, lambda session: None)
    assert [(m["state"], m["seconds_left"]) for m in sent if m["type"] == "state"] == [
        ("countdown", 2), ("countdown", 1), ("attempt", 2), ("attempt", 1), ("result", 0)]


def hit(at, action, confidence=0.9, power=None):
    return {"at": at, "foot": "R", "action": action, "confidence": confidence, "power": power}


def merged(*hits):
    """Feed detections into a running attempt that started at 0. Returns (scored actions, sent messages)."""
    sent = []
    session = s.Session(sent.append, None)
    session.state = "attempt"
    for h in hits:
        session.add_action(h)
    return [(a["t"], a["action"], a["confidence"], a["power"]) for a in session.actions], sent


def test_same_volley_twice_is_one_action_with_the_higher_power():
    actions, sent = merged(hit(1.0, "volley", power=60), hit(1.2, "volley", power=80))
    assert actions == [(1.0, "volley", 0.9, 80)]
    assert len(sent) == 1 and sent[0]["power"] == 60       # sent straight away, on the first detection


def test_most_confident_shot_wins():
    actions, _ = merged(hit(1.0, "ground_shot", 0.6, 50), hit(1.1, "volley", 0.9, None))
    assert actions == [(1.0, "volley", 0.9, 50)]


@pytest.mark.parametrize("hits", [
    (hit(1.0, "turn"), hit(2.4, "turn")),                  # Messi's real turns are this close
    (hit(1.0, "touch"), hit(1.2, "volley", power=70)),
    (hit(1.0, "turn"), hit(1.2, "volley", power=70)),
    (hit(1.0, "touch"), hit(1.2, "turn"))])
def test_separate_movements_stay_separate(hits):
    assert [a[:2] for a in merged(*hits)[0]] == [(h["at"], h["action"]) for h in hits]


def test_merging_counts_from_the_latest_detection():
    assert len(merged(*(hit(t, "volley") for t in (1.0, 1.4, 1.8, 2.4)))[0]) == 2


def test_a_touch_in_between_does_not_split_a_volley():
    assert [a[1] for a in merged(hit(1.0, "volley"), hit(1.05, "touch"), hit(1.1, "volley"))[0]] == ["volley", "touch"]


def test_kick_before_go_does_not_count_afterwards():
    assert merged(hit(-0.1, "volley"), hit(0.1, "volley")) == ([], [])
    assert [a[0] for a in merged(*(hit(t, "touch") for t in (-0.1, 0.1, 0.3, 0.5)))[0]] == [0.5]


def test_new_attempt_forgets_the_last_one():
    async def go():
        session = s.Session(lambda m: None, None)
        session.latest = {"shot": "old"}
        session.start(SCENARIO, "Eesha")
        session.task.cancel()
        assert session.latest == {}
    asyncio.run(go())
