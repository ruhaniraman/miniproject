import { NavLink } from 'react-router-dom'

export type TabId = 'home' | 'year' | 'player' | 'training' | 'leaderboard'

const TABS: { id: TabId; label: string; to: string }[] = [
  { id: 'home', label: 'Home', to: '/home' },
  { id: 'year', label: 'By year', to: '/browse/year/2022' },
  { id: 'player', label: 'By player', to: '/browse/player/messi' },
  { id: 'training', label: 'Training', to: '/training' },
  { id: 'leaderboard', label: 'Leaderboard', to: '/leaderboard' },
]

/** Set by the Training page once all moves are done; until then TRAINING shows a red "!". */
export const TRAINING_DONE_KEY = 'dribbl.trainingDone'

/** White tab bar; the active tab is navy with white text. */
export function Tabs({ active }: { active?: TabId }) {
  const trainingDone = localStorage.getItem(TRAINING_DONE_KEY) === '1'
  return (
    <nav className="tabs cond">
      {TABS.map(t => (
        <NavLink key={t.id} to={t.to} className={t.id === active ? 'tab tab--active' : 'tab'}>
          {t.label}
          {t.id === 'training' && !trainingDone && <span className="tab__badge" aria-label="not done yet">!</span>}
        </NavLink>
      ))}
    </nav>
  )
}
