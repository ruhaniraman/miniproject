import sqlite3
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from backend.live import leaderboard, server, session


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(leaderboard, "DB", tmp_path / "test.db")
    monkeypatch.setattr(server, "PORT", 0)          # any free port, so tests run next to a live backend
    monkeypatch.setattr(session, "COUNTDOWN_S", 0.2)
    monkeypatch.setenv("ACTION_MODEL", "stub")
    monkeypatch.setitem(server.SCENARIOS, "short", {"id": "short", "duration_s": 0.2, "pro_actions": []})
    with TestClient(server.app) as c:
        yield c


def test_scenarios_and_health(client):
    for scenario_id in ("messi_gvardiol", "mbappe_volley"):
        assert client.get(f"/scenarios/{scenario_id}").json()["id"] == scenario_id
    assert client.get("/scenarios/nope").status_code == 404
    health = client.get("/health").json()
    assert health["model"] == "stub (forced)" and health["last_packet_age_s"] is None


def test_play_and_leaderboard(client):
    body = {"scenario_id": "short", "player_name": " Eesha ", "level": "beginner"}
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json()["type"] == "state"
        assert client.post("/session/start", json=body).json() == {"ok": True}
        assert client.post("/session/start", json=body).status_code == 409
        while ws.receive_json()["type"] != "score":
            pass
    assert client.get("/debug/tips").json()[0].startswith("We didn't detect any moves")
    assert client.get("/leaderboard").json() == [{"player_name": "Eesha", "scenario_id": "short", "total": 0, "level": "beginner"}]
    assert server.session.level == "beginner"


def test_bad_start_requests(client):
    assert client.post("/session/start", json={"scenario_id": "nope", "player_name": "A"}).status_code == 404
    assert client.post("/session/start", json={"scenario_id": "short", "player_name": "  "}).status_code == 422
    body = {"scenario_id": "short", "player_name": "A", "level": "nonsense"}
    assert client.post("/session/start", json=body).status_code == 422


def test_leaderboard_keeps_best_score(client):
    for total in (40, 90, 60):
        leaderboard.save("A", "short", total, "advanced")
    leaderboard.save("B", "short", 70, "advanced")
    assert [(r["player_name"], r["total"]) for r in leaderboard.top()] == [("A", 90), ("B", 70)]


def test_scores_from_before_levels_are_kept(client):
    with closing(sqlite3.connect(leaderboard.DB)) as db, db:
        db.execute("CREATE TABLE scores (player_name TEXT, scenario_id TEXT, total INTEGER)")
        db.execute("INSERT INTO scores VALUES ('Old', 'short', 50)")
    leaderboard.save("New", "short", 60, "beginner")
    assert [(r["player_name"], r["level"]) for r in leaderboard.top()] == [("New", "beginner"), ("Old", "intermediate")]
