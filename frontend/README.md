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

## Layout

- `src/components/`: shared components from DESIGN.md section 4 (`Stage`, `MenuShell`, `Tabs`, `KeyHint`, `Card`, `Chip`, `PillButton`, `StatTile`, `Radar`, `Flag`, `CardArt`)
- `src/pages/`: one file per page; pages not built yet use `Placeholder`
- `src/data/moments.ts`: the browse catalogue (copy and card art from the design)
- `src/data/placeholders.ts`: sample values the backend doesn't give yet (player name, best scores)
- `src/api.ts`: HTTP calls to the backend, host taken from `location.hostname`
