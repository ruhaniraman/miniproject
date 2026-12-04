import './leaderboard.css'
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { fetchLeaderboard, type LeaderboardEntry } from '../api'
import { TrophyIcon } from '../components/icons'
import { MenuShell } from '../components/MenuShell'
import { momentByScenario, playableMoments } from '../data/moments'
import { useKeys } from '../hooks/useKeys'
import { loadPrefs } from '../session/prefs'

const HINTS = [
  { keys: '← →', label: 'Moment', colour: 'blue' as const },
  { keys: '↵', label: 'Challenge #1', colour: 'green' as const },
  { keys: 'Esc', label: 'Browse', colour: 'red' as const },
]

const Avatar = ({ ring }: { ring: string }) => (
  <svg width="104" height="104" viewBox="0 0 104 104" aria-hidden="true">
    <circle cx="52" cy="52" r="48" fill="#0E2A4A" stroke={ring} strokeWidth="4" />
    <circle cx="52" cy="44" r="12" fill="#2A3550" /><path d="M30 76c2-14 11-20 22-20s20 6 22 20z" fill="#2A3550" />
  </svg>
)

export function Leaderboard() {
  const navigate = useNavigate()
  const filters = [{ id: 'all', label: 'All moments' }, ...playableMoments().map(m => ({ id: m.scenarioId!, label: m.title }))]
  const [filter, setFilter] = useState(0)
  const [list, setList] = useState<LeaderboardEntry[] | null>(null)
  const [offline, setOffline] = useState(false)
  const me = loadPrefs().name.trim().toLowerCase()

  // Projector view: refresh every 3 s so new scores appear on their own.
  useEffect(() => {
    let alive = true
    const load = () => fetchLeaderboard().then(l => { if (alive) { setList(l); setOffline(false) } }).catch(() => alive && setOffline(true))
    load()
    const id = setInterval(load, 3000)
    return () => { alive = false; clearInterval(id) }
  }, [])

  const f = filters[filter].id
  const rows = (list ?? []).filter(e => f === 'all' || e.scenario_id === f)
  useKeys(e => {
    if (e.key === 'ArrowLeft') setFilter(i => (i + filters.length - 1) % filters.length)
    else if (e.key === 'ArrowRight') setFilter(i => (i + 1) % filters.length)
    else if (e.key === 'Escape') navigate('/browse/year/2022')
    else if (e.key === 'Enter') navigate(`/play/${rows[0]?.scenario_id ?? 'messi_gvardiol'}/ready`)
  })

  const podium = [rows[1], rows[0], rows[2]]
  const meta = [{ cls: 'silver', pos: 2, h: 112 }, { cls: 'gold', pos: 1, h: 152 }, { cls: 'bronze', pos: 3, h: 84 }]
  const title = (id: string) => momentByScenario(id)?.title ?? id

  return (
    <MenuShell activeTab="leaderboard" title="Leaderboard" titleIcon={<TrophyIcon />} hints={HINTS}>
      <div className="lb">
        <section className="lb-left">
          <div className="lb-filters">
            {filters.map((x, i) => (
              <button key={x.id} className={i === filter ? 'chip chip--on cond' : 'chip cond'} onClick={() => setFilter(i)}>{x.label}</button>
            ))}
            <span className="lb-note">{offline ? 'Backend offline' : 'Live · updates every 3 s'}</span>
          </div>
          <div className="lb-podium">
            {podium.map((e, i) => (
              <div key={i} className={`lb-step lb-step--${meta[i].cls}`}>
                {e ? <>
                  <Avatar ring={`var(--${meta[i].cls})`} />
                  <div className="cond lb-step__name">{e.player_name}{e.player_name.toLowerCase() === me ? ' (you)' : ''}</div>
                  <div className="lb-step__block" style={{ height: meta[i].h }}>
                    <div className="cond lb-step__score">{e.total}</div>
                    <div className="cond lb-step__pos">#{meta[i].pos}</div>
                  </div>
                </> : <div className="lb-step__block lb-step__block--empty" style={{ height: meta[i].h }}><div className="cond lb-step__pos">#{meta[i].pos}</div></div>}
              </div>
            ))}
          </div>
        </section>
        <section className="lb-right">
          <table className="lb-table">
            <thead><tr><th>Pos</th><th>Player</th><th>Moment</th><th>Level</th><th>Score</th></tr></thead>
            <tbody>
              {rows.map((e, i) => (
                <tr key={`${e.player_name}-${e.scenario_id}-${e.level}-${i}`} className={e.player_name.toLowerCase() === me ? 'lb-me' : ''}>
                  <td>{i + 1}</td><td><b>{e.player_name}</b></td><td>{title(e.scenario_id)}</td>
                  <td className="lb-level">{e.level ?? 'intermediate'}</td><td className="lb-score">{e.total}</td>
                </tr>
              ))}
              {list && rows.length === 0 && <tr><td colSpan={5} className="lb-empty">No scores yet. Be the first!</td></tr>}
            </tbody>
          </table>
          <div className="lb-foot"><i /> Your row · top 10 · best score per player, moment and level</div>
        </section>
      </div>
    </MenuShell>
  )
}
