# CLAUDE.md — Football moments hackathon project

Read this whole file before doing anything. It is the single source of truth for every teammate's Claude Code session.

## What we are building

People play famous football moments on a real ground and get scored against what the pro actually did:

- **Messi beats Gvardiol** (Argentina vs Croatia, 2022 World Cup semi-final, ~69'): dribble, two turns, cut-back to Álvarez.
- **Mbappé's volley** (Argentina vs France, 2022 World Cup final, ~81').

One ESP32 + MPU6050 on the player's **right leg** streams motion data over Wi-Fi. An ML model detects actions. The backend runs each attempt, scores it, and pushes live updates to a frontend.

Hackathon: Udaya 2.0 at DSCE, **4 December 2026, 12 hours**. Everything except the frontend and pitch is built **before** the event.

## First thing in every session

1. If the user hasn't said which role they are, **ask: P2, P3, P4 or Frontend?**
2. Work **only** inside that role's folders (table below). Read anything else, but don't edit it.
3. Before writing code, **show a short plan and wait for the user's OK**.

## Roles and folders

| Role | Owns (may edit) | Status |
|---|---|---|
| P1 Hardware + firmware | `sensors/` | **Done. Read-only for everyone else.** |
| P2 ML classifier | `ml/` | In progress |
| P3 Backend, live pipeline | `backend/live/`, `backend/__init__.py`, `backend/requirements.txt` | In progress |
| P4 Backend, scenarios + scoring | `backend/scenarios/`, `backend/scoring/` | In progress |
| Frontend + pitch | `frontend/` | In progress. Start with the "Frontend guide" section below. |

The full task list and prompt for each role is in the team's build-plan doc. This file is the summary your session must follow.

## Hard rules (do not break these)

- **Never edit `sensors/`.** It is finished and tested. Use its tools; don't rewrite them.
- **Never change the shared contract below.** If a change seems necessary, STOP and tell the user, so the whole team can agree first.
- **Never edit another role's folder.** If you need something from another role, tell the user exactly what to ask that teammate for, and use a stub with the same interface until it exists.
- **Build the frontend only in `frontend/`.** P3's `debug.html` stays as the backend's test page.
- **Don't deploy anything to the cloud** and don't add Docker, auth or databases beyond SQLite. Deployment is only a written answer for judges (P4).
- **Don't commit:** `secrets.h`, recordings (`data/`, `*_samples.csv`, `*_events.csv` — shared via Google Drive), the StatsBomb cache, SQLite files, virtual environments. Add patterns to `.gitignore` if needed.
- **Only one program can listen on UDP 5005 at a time:** `recorder.py`, `ml/live_test.py` or the backend. If a port error appears, that's why.
- **Don't push to GitHub or merge branches without the user saying so.** Committing locally is fine after each working step.

## How to work

- **Small steps.** One component at a time (e.g. "UDP listener"), then run it, test it, commit it, then move on.
- **Run and test your own code.** Use the tools listed below; fix errors before saying something is done.
- **Explain the why.** The user must defend this work to judges. For each important decision, give 1–2 sentences of reasoning (what, why, why this approach over the alternative).
- **After each step**, summarise what was built in 3–5 lines and give one question a judge might ask about it, with a short answer.
- **Target environment:** Windows laptop, Python 3.11, a venv per person. Keep paths Windows-safe (use `pathlib`). List new dependencies in that folder's `requirements.txt`.

## Shared contract (exact formats — do not change)

### Hardware facts
- One unit, **right leg only**, low on the outer side near the ankle. `foot` is always `"R"`. Keep code able to accept `"L"` later, but don't build for it.
- MPU6050 at **500 Hz**, accelerometer **±16 g** (in g), gyroscope **±2000 °/s** (in °/s, offsets already removed on the device).
- Axes: GY-521 printed X/Y arrows; Z out of the component side.

### 1. Sensor packet (ESP32 → UDP port 5005), every 50 ms
```json
{"foot": "R", "seq": 1042, "samples": [[t_us, ax, ay, az, gx, gy, gz], ... 25 samples]}
```
- `t_us` = ESP32 `micros()`. It **wraps every 71.6 minutes**: always compute differences as `(b - a) % 2**32`.
- `seq` +1 per packet; gaps = dropped packets.

### 2. ML model interface (P2 → P3), file `ml/action_model.py`
```python
model = ActionModel.load("model.joblib")
result = model.predict(window, "R")   # window: numpy (200, 6) = last 400 ms, columns ax, ay, az, gx, gy, gz
# -> {"action": "volley", "confidence": 0.91, "power": 74}
result = model.predict(window, "R", level="beginner")   # optional: "beginner" | "intermediate" (default) | "advanced"
```
Actions: `idle`, `run`, `touch`, `turn`, `ground_shot`, `volley`. `power` 0–100 for shots, else `None`. Must run in < 10 ms.
`level` changes **only `power`**, never the action or confidence (see "Power levels" below). An unknown level raises `ValueError`.

### 3. Scenario JSON (P4 → P3 → frontend), files `backend/scenarios/data/<id>.json`
```json
{
  "id": "messi_gvardiol",
  "title": "Messi beats Gvardiol",
  "match": "Argentina 3-0 Croatia, 2022 World Cup semi-final",
  "player": {"name": "Lionel Messi", "team": "Argentina"},
  "duration_s": 10.0,
  "pitch": {"length": 120, "width": 80},
  "frames": [{"t": 0.0, "ball": [61.2, 40.1], "players": [{"id": "a1", "team": "attack", "x": 60.0, "y": 38.5, "is_target": true}]}],
  "pro_actions": [{"t": 1.2, "action": "touch", "foot": "L"}]
}
```
StatsBomb 120 × 80 coordinates, attacking left to right, 10 frames per second, exactly one `is_target`. Second id: `mbappe_volley`.

### 4. Scoring interface (P4 → P3)
```python
from backend.scoring.score import score_attempt
result = score_attempt(scenario, user_actions)
# user_actions: [{"t": 3.21, "foot": "R", "action": "turn", "confidence": 0.91, "power": None}, ...]
# -> {"total": 78, "breakdown": {"sequence": 45, "timing": 20, "power": 13}}   # breakdown sums to total
```
Scoring **ignores the `foot` field** (the player only wears a right-leg sensor; Messi is left-footed).

### 5. Backend HTTP + WebSocket (P3 → frontend), port 8000
- `GET /scenarios`, `GET /scenarios/{id}`, `POST /session/start {"scenario_id", "player_name", "level"}`, `GET /leaderboard`, `GET /health`
- `level` is optional: `"beginner"`, `"intermediate"` or `"advanced"`, default `"intermediate"`. The backend passes it to `model.predict(..., level=...)`; each leaderboard entry includes it.
- WebSocket `/ws`:
```json
{"type": "state", "state": "idle|countdown|attempt|result", "seconds_left": 3}
{"type": "action", "t": 3.21, "foot": "R", "action": "turn", "confidence": 0.91, "power": null}
{"type": "sensor", "foot": "R", "accel_mag": 2.4}
{"type": "score", "total": 78, "breakdown": {"sequence": 45, "timing": 20, "power": 13}}
```
`t` = seconds since the attempt started. `sensor` is sent 20 times a second. Only `touch`, `turn`, `ground_shot`, `volley` are sent as actions.

## Power levels (agreed 4 December 2026)

The player picks a level before an attempt instead of a boys/girls option: kick strength varies more between people than between groups. Power comes from the leg's swing speed (°/s) on a straight line through two points:

| Level | Power 10 at | Power 95 at | Volley full marks (power 80) | Ground shot full marks (power 50) | Fits |
|---|---|---|---|---|---|
| `beginner` | 500 °/s | 900 °/s | 829 °/s | 688 °/s | gentle or new players |
| `intermediate` (default) | 500 °/s | 1100 °/s | 994 °/s | 782 °/s | most players |
| `advanced` | 500 °/s | 1300 °/s | 1159 °/s | 876 °/s | strong kickers |

- Numbers come from 4 team members' recorded shots: at the matching level, each person's hardest volleys reach full marks.
- Below 500 °/s every level shares one line (0 at rest, 10 at 500), so an easier level never scores lower.
- The numbers live in `ml/power.py` (`LEVEL_HIGH_SPEED`), not in `model.joblib`: changing them needs no retraining. Tests: `python ml/test_power_levels.py`.
- P4's scoring is unchanged (full power marks at volley 80, ground_shot 50).
- Frontend (at the hackathon): a level picker on the start screen; show the level on the leaderboard.

## Frontend guide: using the backend

The exact formats are in sections 3 and 5 of the shared contract. This adds how the backend behaves. `backend/live/debug.html` is a small working example of everything here, and `http://localhost:8000/docs` lets you try the HTTP routes.

### Run it without the sensor

Needs Python 3.11 or newer. Run from the project folder in PowerShell (setup, hotspot and firewall steps: `backend/live/README.md`):
```powershell
$env:ACTION_MODEL="stub"; .venv\Scripts\python -m backend.live.server    # terminal 1
.venv\Scripts\python sensors/tools/fake_foot.py --foot R                 # terminal 2
```
The stub is a simple stand-in model. The real model correctly ignores the fake kicks, so without the stub every attempt scores 0. Scores with the stub are low because the kicks come at random times.

### Connecting

- Use `http://<host>:8000` and `ws://<host>:8000/ws`. Take the host from `location.hostname`, not a fixed `localhost`, so phones on the hotspot work too.
- The backend has no HTTPS. A page served over `https://` can't connect to it.
- Any origin is allowed (CORS), so a dev server on another port works.
- The browser never sends anything on `/ws`. If it closes, reconnect after about 1 s.

### HTTP routes

| Route | Returns |
|---|---|
| `GET /scenarios` | List of `{id, title, match, player: {name, team}, duration_s}`, for a menu |
| `GET /scenarios/{id}` | The full scenario, with `frames` and `pro_actions`. 404 if unknown |
| `POST /session/start` | `{"ok": true}`, and the countdown starts |
| `GET /leaderboard` | Top 10, best first: `[{"player_name": "Asha", "scenario_id": "mbappe_volley", "total": 55, "level": "advanced"}]` |
| `GET /health` | `{"model": "ml", "state": "idle", "bad_packets": 0, "packet_rate": 20.0, "received": 71, "dropped": 0, "last_packet_age_s": 0.03}` |
| `GET /debug/tips` | Up to 3 coaching tips (strings) for the last attempt, `[]` unless the state is `result`. **Not part of the shared contract:** agree with P3 before relying on it |

- `POST /session/start` errors: 404 unknown scenario, 409 someone is already playing, 422 bad `player_name` (1 to 30 characters) or `level`. `detail` is a string for 404 and 409, but a list for 422.
- The leaderboard keeps the best score per player name, scenario and level, so one player can appear several times.
- No sensor data: `last_packet_age_s` is `null` or above 2. Normal `packet_rate` is about 20.
- `model` is `ml` for the real model. Anything starting with `stub` is the stand-in.

### One attempt, in order

1. `POST /session/start`. The first `countdown` message can arrive before the reply.
2. `state: countdown` with `seconds_left` 3, 2, 1.
3. `state: attempt`, then again every second as `seconds_left` falls. **The first one is t = 0:** start the animation clock there, and don't restart it on the later ones.
4. `action` messages, during the attempt only.
5. `state: result`, then straight after it `score`.

- The state stays `result` until the next start. `idle` means nobody has played since the server started, or an attempt failed (no `score` is sent).
- There is one player at a time, and every open page gets the same messages.
- A page opened mid-game gets the current state at once, but not earlier actions or scores.
- Each movement is sent once, when first detected. If the backend then corrects its type or power, only the score uses the correction.
- `accel_mag` is in g: about 1 when standing still. `debug.html` draws it from 0 to 16.
- `total` is 0 to 100: `sequence` up to 50, `timing` up to 30, `power` up to 20. An action's `power` is 0 to 100, or `null` for touches and turns.

### Drawing a scenario

- Pitch is 120 × 80. **y = 0 is the top edge and y grows downwards.** The attack goes left to right, to the goal at x = 120, centred on y = 40.
- Frames are 0.1 s apart, so the frame at time `t` is `frames[Math.min(Math.floor(t * 10), frames.length - 1)]`. Blend between frames for smooth movement.
- Player ids and their order are the same in every frame. `a1` is the pro (`is_target`). The other players have no names.
- Not all 22 players are there: Messi has 17, Mbappé 21.
- The last 2 s are frozen on purpose, so a late player can still score.
- Positions are StatsBomb data, with the movement between events reconstructed. Credit StatsBomb on screen.

| Scenario | Length | Pro's actions |
|---|---|---|
| `messi_gvardiol` | 16.0 s | touch 1.5 s, turn 8.7 s, turn 10.1 s, ground_shot 12.89 s |
| `mbappe_volley` | 9.3 s | volley 6.43 s |

Read these from `pro_actions`; don't copy them into the code.

### Audio cues

The player is moving and can't watch the screen, so each move has to be called out. `debug.html` beeps for the countdown and says each move 0.8 s before the pro's time. Browsers only allow sound after a click, so create the `AudioContext` in the Start button's handler.

## Tools that already exist (in `sensors/tools/`)

```bash
python sensors/tools/fake_foot.py --foot R                      # synthetic packets, fake kick every 4 s (--kick-every N)
python sensors/tools/fake_foot.py --foot R --mode replay --csv data/<file>_samples.csv --loop
python sensors/tools/recorder.py --person NAME                  # record + label (keys 1-6, m = LABEL/TAP mode, q = quit)
python sensors/tools/check_recording.py data/<file>_samples.csv # verify 500 Hz, gaps, saturation
```
Recorder output: `<person>_<datetime>_samples.csv` (foot, seq, t_us, ax, ay, az, gx, gy, gz, label, person) and `<person>_<datetime>_events.csv` (event_id, pc_time, pc_time_iso, label, person, L_seq, L_t_us_est, R_seq, R_t_us_est). Taps are ~0.2–0.3 s late: search ±0.5 s for the real peak.

## Where to STOP (definition of done)

When every item for your role passes, **stop**. Summarise what was built, how to run it, and what is left for integration. Do not add extra features, refactors or "nice to haves" unless the user asks.

**P2 — ML**
- [ ] `ml/action_model.py` matches interface 2 exactly; `model.joblib` saved.
- [ ] Leave-one-person-out results + confusion matrix image saved.
- [ ] `ml/live_test.py` prints live actions from the real sensor.
- [ ] `ml/pro_actions.py` returns action lists for both moments.

**P3 — Live pipeline**
- [ ] With `fake_foot.py --foot R` running: `debug.html` can start a session for either scenario, shows live actions and gets a score back.
- [ ] Uses the stub model / placeholder scoring when P2's or P4's files are missing, and switches automatically when they exist.
- [ ] `/health` reports packet rate, drops, last-packet age, model in use.
- [ ] README section: run on one laptop, then on the phone hotspot (Windows firewall steps).

**P4 — Scenarios + scoring**
- [ ] `messi_gvardiol.json` and `mbappe_volley.json` pass `validate.py` and look right in the GIF preview.
- [ ] `build_scenario --match-id N --event-id X` turns any event into a scenario; `--list-goals` works.
- [ ] `score_attempt` passes its pytest tests (perfect ≈ 100, empty = 0, late volley = partial).
- [ ] Written deployment-architecture answer for judges saved in `backend/scenarios/DEPLOYMENT.md`.

## Integration order (for whoever merges)

1. P4's scenario files + `score_attempt` → P3 switches off its placeholders.
2. P2's `action_model.py` + `model.joblib` → P3 switches off the stub model.
3. Real sensor on the hotspot → full run through `debug.html` for both moments.
4. Hackathon day: frontend connects to `/ws` and the HTTP routes above.
