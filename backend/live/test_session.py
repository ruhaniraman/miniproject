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
        session.add_action(volley(session.started - 0.05))   # just before GO: ignored
        session.add_action(volley(session.started + 0.2))

    session, sent, saved = play(SCENARIO, kick)
    states = [m["state"] for m in sent if m["type"] == "state"]
    assert list(dict.fromkeys(states)) == ["countdown", "attempt", "result"]
    assert [m for m in sent if m["type"] == "action"] == [
        {"type": "action", "t": 0.2, "foot": "R", "action": "volley", "confidence": 0.9, "power": 90}]
    assert sent[-1] == {"type": "score", "total": 100, "breakdown": {"sequence": 50, "timing": 30, "power": 20}}
    assert saved == [("Eesha", "test", 100)]


def test_doing_nothing_scores_zero():
    assert play(SCENARIO, lambda session: None)[2] == [("Eesha", "test", 0)]


def test_a_crash_frees_the_session():
    broken = {"id": "test", "duration_s": 0.1}               # no pro_actions, so scoring fails
    session, _, saved = play(broken, lambda session: None)
    assert session.state == "idle" and not saved


def test_seconds_count_down(monkeypatch):
    monkeypatch.setattr(s, "COUNTDOWN_S", 2)
    _, sent, _ = play({**SCENARIO, "duration_s": 1.3}, lambda session: None)
    assert [(m["state"], m["seconds_left"]) for m in sent if m["type"] == "state"] == [
        ("countdown", 2), ("countdown", 1), ("attempt", 2), ("attempt", 1), ("result", 0)]
