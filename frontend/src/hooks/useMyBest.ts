import { useEffect, useState } from 'react'
import { fetchLeaderboard, type LeaderboardEntry } from '../api'
import { loadPrefs } from '../session/prefs'

/** The current player's name (from Pre-match) and best scores from GET /leaderboard (top 10 only). */
export function useMyBest() {
  const name = loadPrefs().name.trim() || 'Guest'
  const [list, setList] = useState<LeaderboardEntry[]>([])
  useEffect(() => {
    const ctrl = new AbortController()
    fetchLeaderboard(ctrl.signal).then(setList).catch(() => setList([]))
    return () => ctrl.abort()
  }, [])
  const mine = list.filter(e => e.player_name.toLowerCase() === name.toLowerCase())
  const best = mine.length ? Math.max(...mine.map(e => e.total)) : null
  const bestFor = (scenarioId?: string) => {
    const s = mine.filter(e => e.scenario_id === scenarioId)
    return s.length ? Math.max(...s.map(e => e.total)) : null
  }
  return { name, best, bestFor }
}
