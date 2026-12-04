"""The backend: sensor in, live updates out (shared contract, section 5).

Run from the project folder:  python -m backend.live.server
"""
import asyncio
import json
import math
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

import uvicorn
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, StringConstraints

from backend.live import leaderboard
from backend.live.detector import Detector
from backend.live.listener import PORT, start_listener
from backend.live.model import DEFAULT_LEVEL, ROOT, Level, load_model
from backend.live.session import Session

SCENARIOS = {}
for path in sorted((ROOT / "backend" / "scenarios" / "data").glob("*.json")):
    SCENARIOS[path.stem] = json.loads(path.read_text(encoding="utf-8"))

clients = set()   # one queue of outgoing messages per open browser


def send(message):
    for queue in clients:
        queue.put_nowait(message)


session = Session(send, leaderboard.save)


@asynccontextmanager
async def lifespan(app):
    """Runs once when the server starts, and again after the yield when it stops."""
    model, app.state.model_name = load_model()
    detector = Detector(model)

    def on_packet(foot, stream):                       # 20 times a second
        hit = detector.detect(stream.window(), foot, time.monotonic(), session.level)
        if hit:
            session.add_action(hit)
        peak = max(math.hypot(*row[1:4]) for row in list(stream.rows)[-25:])
        send({"type": "sensor", "foot": foot, "accel_mag": round(peak, 2)})

    transport, app.state.listener = await start_listener(on_packet, port=PORT)
    print(f"Model: {app.state.model_name}. Waiting for the sensor on UDP {PORT}.", flush=True)
    yield
    transport.close()


app = FastAPI(title="Football moments", lifespan=lifespan)
# The frontend runs on its own port, and browsers block that unless we allow it.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class StartRequest(BaseModel):
    scenario_id: str
    player_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
    level: Level = DEFAULT_LEVEL


@app.get("/", include_in_schema=False)
async def debug_page():
    return FileResponse(Path(__file__).parent / "debug.html")


@app.get("/debug/tips", include_in_schema=False)
async def debug_tips():
    """Only for debug.html; not part of the shared contract."""
    from backend.live.tips import get_tips   # here, so a change in P4's matching can't stop the server
    return get_tips(session.scenario, session.actions) if session.state == "result" else []


@app.get("/scenarios")
async def list_scenarios():
    """Short version for a menu; frames and actions come from /scenarios/{id}."""
    return [{k: s[k] for k in ("id", "title", "match", "player", "duration_s")} for s in SCENARIOS.values()]


@app.get("/scenarios/{scenario_id}")
async def get_scenario(scenario_id: str):
    if scenario_id not in SCENARIOS:
        raise HTTPException(404, "Unknown scenario")
    return SCENARIOS[scenario_id]


@app.post("/session/start")
async def start_session(request: StartRequest):
    scenario = await get_scenario(request.scenario_id)
    if not session.start(scenario, request.player_name, request.level):
        raise HTTPException(409, "Someone is already playing")
    return {"ok": True}


@app.get("/leaderboard")
async def get_leaderboard():
    return leaderboard.top()


@app.get("/health")
async def health():
    listener = app.state.listener
    return {"model": app.state.model_name, "state": session.state, "bad_packets": listener.bad_packets,
            **listener.feet["R"].stats(time.monotonic())}


@app.websocket("/ws")
async def live_updates(ws: WebSocket):
    await ws.accept()
    queue = asyncio.Queue()
    queue.put_nowait(session.state_message())   # so a page opened mid-game shows the right state
    clients.add(queue)

    async def forward():
        while True:
            await ws.send_json(await queue.get())

    sender = asyncio.create_task(forward())
    try:
        while True:
            await ws.receive_text()             # we expect nothing; this notices the browser leaving
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(queue)
        sender.cancel()


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000, access_log=False)
