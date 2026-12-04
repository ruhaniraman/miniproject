# Live backend

Receives the leg sensor's data, detects actions, runs each attempt, scores it and sends live updates to the browser.

```
ESP32 --UDP 5005--> listener.py -> detector.py (+ model.py) -> session.py -> server.py --port 8000--> browser
```

Run every command in PowerShell from the project folder.

## Set up (once)

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r backend/requirements.txt
```

## Run on one laptop, without the sensor

Terminal 1:
```powershell
$env:ACTION_MODEL="stub"
.venv\Scripts\python -m backend.live.server
```
Terminal 2:
```powershell
.venv\Scripts\python sensors/tools/fake_foot.py --foot R
```
Open http://localhost:8000 and press **Start**.

The stub is a simple stand-in model. It is needed here because the real model correctly ignores the fake kicks.

## Run with the real sensor, on the phone hotspot

1. Turn on the hotspot (2.4 GHz) and connect the laptop to it.
2. Run `ipconfig` and find the Wi-Fi **IPv4 Address**. It must match `LAPTOP_IP` in the sensor's `secrets.h`. If it doesn't, ask P1 to update and re-flash it.
3. Allow the ports through Windows Firewall, once per laptop. Open PowerShell **as administrator**:
   ```powershell
   New-NetFirewallRule -DisplayName "Football sensor" -Direction Inbound -Protocol UDP -LocalPort 5005 -Action Allow
   New-NetFirewallRule -DisplayName "Football backend" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow
   ```
4. Open a **new** terminal, so the stub setting is gone, and start the server:
   ```powershell
   .venv\Scripts\python -m backend.live.server
   ```
   It should print `Model: ml`.
5. Switch on the sensor and keep it still for 2 seconds.
6. Open http://localhost:8000. The bottom line should say about 20 packets/s.
7. Other devices on the hotspot can open `http://<laptop IP>:8000`.

## If something is wrong

| Problem | Fix |
|---|---|
| `Can't listen on UDP 5005` | Close `recorder.py`, `ml/live_test.py` or the other backend. Only one can run at a time. |
| `NO SENSOR DATA` | Check the sensor is on, then steps 2 and 3. |
| Still no data after step 3 | Windows may have a rule blocking Python. Open "Windows Defender Firewall with Advanced Security", then Inbound Rules, and delete any **python.exe** rule marked as blocked. |
| `Model: stub (ml model failed: ...)` | Run the install command again. P2's model needs an exact scikit-learn version. |
| Actions are missed or wrong | P2 can tune `ml/live_config.json`. Restart the server afterwards. |
| Clear the leaderboard | Stop the server and delete `backend/live/leaderboard.db`. |

## For the frontend

The routes and messages are in section 5 of `CLAUDE.md`. `debug.html` is a small working example, and http://localhost:8000/docs lets you try the HTTP routes.

## Tests

```powershell
.venv\Scripts\python -m pytest backend
```
