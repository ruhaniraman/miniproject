import { Navigate, Route, Routes } from 'react-router-dom'
import { Stage } from './components/Stage'
import { BrowseYear } from './pages/BrowseYear'
import { Placeholder } from './pages/Placeholder'

// Routes from design/DESIGN.md section 5.
export function App() {
  return (
    <Routes>
      <Route path="/" element={<Placeholder name="Attract" />} />
      <Route path="/home" element={<Placeholder name="Home" />} />
      <Route path="/browse/year" element={<Navigate to="/browse/year/2022" replace />} />
      <Route path="/browse/year/:year" element={<Stage><BrowseYear /></Stage>} />
      <Route path="/browse/player/*" element={<Placeholder name="Browse by player" />} />
      <Route path="/training" element={<Placeholder name="Training" />} />
      <Route path="/play/:moment/ready" element={<Placeholder name="Pre-match" />} />
      <Route path="/play/:moment/results" element={<Placeholder name="Results" />} />
      <Route path="/play/:moment" element={<Placeholder name="Game" />} />
      <Route path="/leaderboard" element={<Placeholder name="Leaderboard" />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
