import { Navigate, Route, Routes } from 'react-router-dom'
import { Stage } from './components/Stage'
import { BrowseYear } from './pages/BrowseYear'
import { Game } from './pages/Game'
import { Leaderboard } from './pages/Leaderboard'
import { Placeholder } from './pages/Placeholder'
import { PreMatch } from './pages/PreMatch'
import { Results } from './pages/Results'

// Routes from design/DESIGN.md section 5. Home and Attract are not built yet, so they open Browse.
export function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/browse/year/2022" replace />} />
      <Route path="/home" element={<Navigate to="/browse/year/2022" replace />} />
      <Route path="/browse/year" element={<Navigate to="/browse/year/2022" replace />} />
      <Route path="/browse/year/:year" element={<Stage><BrowseYear /></Stage>} />
      <Route path="/browse/player/*" element={<Placeholder name="Browse by player" />} />
      <Route path="/training" element={<Placeholder name="Training" />} />
      <Route path="/play/:moment/ready" element={<PreMatch />} />
      <Route path="/play/:moment/results" element={<Stage><Results /></Stage>} />
      <Route path="/play/:moment" element={<Game />} />
      <Route path="/leaderboard" element={<Stage><Leaderboard /></Stage>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
