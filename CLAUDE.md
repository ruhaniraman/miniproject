# CLAUDE.md — Football moments hackathon project

Read this whole file before doing anything. It is the single source of truth for every teammate's Claude Code session.

## What we are building

People play famous football moments on a real ground and get scored against what the pro actually did:

- **Messi beats Gvardiol** (Argentina vs Croatia, 2022 World Cup semi-final, ~69'): dribble, two turns, cut-back to Álvarez.
- **Mbappé's volley** (Argentina vs France, 2022 World Cup final, ~81').

One ESP32 + MPU6050 on the player's **right leg** streams motion data over Wi-Fi. An ML model detects actions. The backend runs each attempt, scores it, and pushes live updates to a frontend.

Hackathon: Udaya 2.0 at DSCE, **4 December 2026, 12 hours**. Everything except the frontend and pitch is built **before** the event.

## First thing in every session

1. If the user hasn't said which role they are, **ask: P2, P3 or P4?**
2. Work **only** inside that role's folders (table below). Read anything else, but don't edit it.
3. Before writing code, **show a short plan and wait for the user's OK**.

## Roles and folders

| Role | Owns (may edit) | Status |
|---|---|---|
| P1 Hardware + firmware | `sensors/` | **Done. Read-only for everyone else.** |
| P2 ML classifier | `ml/` | In progress |
| P3 Backend, live pipeline | `backend/live/`, `backend/__init__.py`, `backend/requirements.txt` | In progress |
| P4 Backend, scenarios + scoring | `backend/scenarios/`, `backend/scoring/` | In progress |
| Frontend + pitch | `frontend/` | **Built at the hackathon. Do not start it now.** |

The full task list and prompt for each role is in the team's build-plan doc. This file is the summary your session must follow.

## Hard rules (do not break these)

- **Never edit `sensors/`.** It is finished and tested. Use its tools; don't rewrite them.
- **Never change the shared contract below.** If a change seems necessary, STOP and tell the user, so the whole team can agree first.
- **Never edit another role's folder.** If you need something from another role, tell the user exactly what to ask that teammate for, and use a stub with the same interface until it exists.
- **Don't build the frontend, React or 3D now.** P3's plain `debug.html` is the only UI before the hackathon.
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
