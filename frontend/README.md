# dribbl frontend

React + TypeScript + Vite. The design source is `dribbl-design-kit/design/` (kept out of git).

## Run

```powershell
cd frontend
npm install
npm run dev      # http://localhost:5173/browse/year/2022 (also on the hotspot: --host is on)
npm test         # unit tests for the pure logic
npm run build    # type-check and production build into dist/
```

The backend runs separately on port 8000 (see the "Frontend guide" in `CLAUDE.md`). Without it the
page still renders, shows "Backend offline", and disables Play.

## Demo day (one laptop, three terminals, PowerShell, from the project folder)

```powershell
.venv\Scripts\python -m backend.live.server              # 1: backend on :8000 (real model)
cd frontend; npm run dev                                   # 2: http://localhost:5173
.venv\Scripts\python sensors/tools/fake_foot.py --foot R  # 3: ONLY without the real sensor
```
Without the real sensor, start the backend with `$env:ACTION_MODEL="stub"` first, or every attempt scores 0.

Flow: Browse (arrows, ↵) → Pre-match (type a name, B/M/A level, ↵) → 3-2-1 → Game (1/2/3 camera,
I/U mode) → Results (↵ try again, N next, L leaderboard). Weak laptop (fps under ~40)? Open any page once with `?shadows=0`
(remembered; `?shadows=1` turns them back on). Open `/leaderboard` on a second screen or projector: it refreshes every 3 s.

## Layout

- `src/components/`: shared components from DESIGN.md section 4 (`Stage`, `MenuShell`, `Tabs`, `KeyHint`, `Card`, `Chip`, `PillButton`, `StatTile`, `Radar`, `Flag`, `CardArt`)
- `src/pages/`: one file per page; pages not built yet use `Placeholder`
- `src/data/moments.ts`: the browse catalogue (copy and card art from the design)
- `src/data/placeholders.ts`: sample values the backend doesn't give yet (player name, best scores)
- `src/api.ts`: HTTP calls to the backend, host taken from `location.hostname`
