import './results.css'
import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { fetchLeaderboard } from '../api'
import { CoachTips } from '../components/CoachTips'
import { TrophyIcon } from '../components/icons'
import { MenuShell } from '../components/MenuShell'
import { PillButton } from '../components/PillButton'
import { momentByScenario, playableMoments } from '../data/moments'
import { useKeys } from '../hooks/useKeys'
import { useScenario } from '../hooks/useScenario'
import { actionLabel } from '../logic'
import { moveRows, POWER, SEQUENCE, TIMING, tier } from '../scoring'
import { useSession } from '../session/SessionProvider'

const HINTS = [
  { keys: '↵', label: 'Try again', colour: 'green' as const },
  { keys: 'N', label: 'Next moment', colour: 'blue' as const },
  { keys: 'L', label: 'Leaderboard', colour: 'amber' as const },
  { keys: 'Esc', label: 'Browse', colour: 'red' as const },
]

const fmt = (t: number) => `0:${t.toFixed(1).padStart(4, '0')}`

export function Results() {
  const { moment: id } = useParams()
  const navigate = useNavigate()
  const session = useSession()
  const m = momentByScenario(id)
  const { scenario } = useScenario(id)
  const attempt = session.attempt?.scenarioId === id ? session.attempt : null
  const score = attempt?.score
  const [rank, setRank] = useState<number | null>(null)

  const others = playableMoments().filter(x => x.scenarioId !== id)
  const nextId = others[0]?.scenarioId ?? id
  useKeys(e => {
    const k = e.key.toLowerCase()
    if (k === 'enter') { e.preventDefault(); navigate(`/play/${id}/ready`) }
    else if (k === 'n') navigate(`/play/${nextId}/ready`)
    else if (k === 'l') navigate('/leaderboard')
    else if (k === 'escape') navigate('/browse/year/2022')
  })

  useEffect(() => {
    if (!score || !attempt) return
    const ctrl = new AbortController()
    fetchLeaderboard(ctrl.signal).then(list => {
      const i = list.findIndex(e => e.player_name === attempt.playerName && e.scenario_id === id && (e.level ?? attempt.level) === attempt.level)
      setRank(i >= 0 ? i + 1 : null)
    }).catch(() => setRank(null))
    return () => ctrl.abort()
  }, [score, attempt, id])

  if (!score || !attempt || !m) {
    return (
      <MenuShell title="Full time" titleIcon={<TrophyIcon />} hints={HINTS}>
        <div className="res-empty">
          <div className="cond res-empty__title">No attempt yet</div>
          <div>Play a moment and your score shows up here.</div>
          <Link className="pill pill--primary pill--round cond" to={`/play/${id ?? 'messi_gvardiol'}/ready`}><span className="pill__key">↵</span>Play</Link>
        </div>
      </MenuShell>
    )
  }

  const rows = scenario ? moveRows(scenario.pro_actions, attempt.actions) : []
  const hits = rows.filter(r => r.user).length
  const proName = scenario?.player.name.split(' ').pop() ?? 'Pro'
  const duration = scenario?.duration_s ?? 1
  const pos = (t: number) => `${Math.min(97, Math.max(3, (t / duration) * 100))}%`
  const bars = [
    { label: 'Move accuracy', value: score.breakdown.sequence, max: SEQUENCE, colour: 'var(--mint)' },
    { label: 'Timing', value: score.breakdown.timing, max: TIMING, colour: 'var(--lime)' },
    { label: 'Power', value: score.breakdown.power, max: POWER, colour: 'var(--sky)' },
  ]

  return (
    <MenuShell title="Full time" titleIcon={<TrophyIcon />} hints={HINTS}>
      <div className="res">
        <section className="res-left">
          <div className="res-hero">
            <div className="res-photo">
              <div className="res-photo__stripe" />
              <svg width="150" height="150" viewBox="0 0 150 150" style={{ position: 'absolute', left: 0, top: 14 }} aria-hidden="true">
                <circle cx="75" cy="56" r="26" fill="#2A3550" /><path d="M28 150c3-36 22-52 47-52s44 16 47 52z" fill="#2A3550" />
              </svg>
              <div className="cond res-photo__num">{m.play?.shirt ?? 10}</div>
              <div className="res-photo__label">{m.title.toUpperCase()}</div>
            </div>
            <div>
              <div className="res-as">YOU AS No. {m.play?.shirt ?? 10}</div>
              <div className="cond res-name">{attempt.playerName}</div>
              <div className="cond res-score">{score.total}</div>
              <div className="res-outof">out of 100 · <span className="res-level">{attempt.level}</span></div>
            </div>
          </div>
          <div className="res-badges">
            <span className="cond res-badge res-badge--tier">{tier(score.total)}</span>
            {rank && <span className="cond res-badge res-badge--rank">#{rank} on the board</span>}
          </div>
          {bars.map(b => (
            <div key={b.label} className="res-bar">
              <div className="res-bar__row"><span>{b.label}</span><span><b>{b.value}</b>/{b.max}</span></div>
              <div className="res-bar__track"><div style={{ width: `${(b.value / b.max) * 100}%`, background: b.colour }} /></div>
            </div>
          ))}
        </section>

        <section className="res-mid">
          <div className="cond res-label">Move by move · {hits} of {rows.length} hit</div>
          <div className="res-rows">
            {rows.map((r, i) => (
              <div key={i} className={r.user ? 'res-row' : 'res-row res-row--miss'}>
                <span className="res-row__t">{fmt(r.pro.t)}</span>
                <span className="cond res-row__name">
                  {actionLabel(r.pro.action)}
                  {r.user && r.gap != null && <small>{Math.abs(r.gap) < 0.05 ? 'on time' : `${Math.abs(r.gap).toFixed(1)} s ${r.gap > 0 ? 'late' : 'early'}`}{r.user.power != null ? ` · power ${r.user.power}` : ''}</small>}
                </span>
                <span className={r.user ? 'res-row__mark' : 'res-row__mark res-row__mark--miss'}>{r.user ? '✓' : '✗'}</span>
                <span className={r.user ? 'cond res-row__pct' : 'cond res-row__pct res-row__pct--miss'}>{r.user ? r.percent : 'Miss'}</span>
              </div>
            ))}
          </div>
          <div className="cond res-label" style={{ marginTop: 12 }}>You vs {proName}</div>
          <div className="res-lane"><span className="cond">{proName}</span><div>{rows.map((r, i) => <i key={i} className="dot dot--pro" style={{ left: pos(r.pro.t) }} />)}</div></div>
          <div className="res-lane"><span className="cond">You</span><div>{attempt.actions.map((a, i) => <i key={i} className="dot dot--you" title={actionLabel(a.action)} style={{ left: pos(a.t) }} />)}</div></div>
        </section>

        <section className="res-right">
          <CoachTips tips={attempt.tips} />
          <div className="res-actions">
            <PillButton keyCap="↵" onClick={() => navigate(`/play/${id}/ready`)}>Try again</PillButton>
            <PillButton variant="secondary" keyCap="N" onClick={() => navigate(`/play/${nextId}/ready`)}>Next</PillButton>
            <PillButton variant="secondary" keyCap="L" onClick={() => navigate('/leaderboard')}>Leaderboard</PillButton>
          </div>
        </section>
      </div>
    </MenuShell>
  )
}
