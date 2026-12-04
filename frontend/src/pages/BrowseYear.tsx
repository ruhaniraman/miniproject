import './browse-year.css'
import { forwardRef, useEffect, useMemo, useRef, useState } from 'react'
import { Navigate, useNavigate, useParams } from 'react-router-dom'
import { Card } from '../components/Card'
import { CardArt } from '../components/CardArt'
import { Chip } from '../components/Chip'
import { Flag } from '../components/Flag'
import { TrophyIcon } from '../components/icons'
import { MenuShell } from '../components/MenuShell'
import { PillButton } from '../components/PillButton'
import { Radar } from '../components/Radar'
import { StatTile } from '../components/StatTile'
import { DEFAULT_YEAR, YEARS, momentsForYear, type Moment } from '../data/moments'
import { YOUR_BEST } from '../data/placeholders'
import { useKeys } from '../hooks/useKeys'
import { useScenarios, type ScenariosState } from '../hooks/useScenarios'
import { moveChips, moveInGrid, stepYear, type Arrow } from '../logic'

const HINTS = [
  { keys: '↵', label: 'Select', colour: 'green' as const },
  { keys: 'Esc', label: 'Back', colour: 'amber' as const },
  { keys: 'Q E', label: 'Change year', colour: 'blue' as const },
  { keys: 'T', label: 'Training', colour: 'red' as const },
]

type Availability = 'playable' | 'coming-soon' | 'offline' | 'loading'

function availability(m: Moment, scenarios: ScenariosState): Availability {
  if (!m.scenarioId) return 'coming-soon'
  if (scenarios.status === 'loading') return 'loading'
  if (scenarios.status === 'offline') return 'offline'
  return scenarios.byId[m.scenarioId] ? 'playable' : 'coming-soon'
}

export function BrowseYear() {
  const { year: yearParam } = useParams()
  const year = Number(yearParam)
  if (!(YEARS as readonly number[]).includes(year)) return <Navigate to={`/browse/year/${DEFAULT_YEAR}`} replace />
  return <BrowseYearPage key={year} year={year} />
}

function BrowseYearPage({ year }: { year: number }) {
  const navigate = useNavigate()
  const scenarios = useScenarios()
  const moments = momentsForYear(year)
  const avail = useMemo(() => moments.map(m => availability(m, scenarios)), [moments, scenarios])
  const playableCount = moments.filter(m => m.scenarioId).length
  const [index, setIndex] = useState(0)
  const selected = moments[index] as Moment | undefined
  const cardRefs = useRef<(HTMLButtonElement | null)[]>([])

  useEffect(() => { cardRefs.current[index]?.scrollIntoView({ block: 'nearest' }) }, [index])

  const play = (i: number) => {
    const m = moments[i]
    if (m?.scenarioId && avail[i] === 'playable') navigate(`/play/${m.scenarioId}/ready`)
  }
  const goYear = (dir: -1 | 1) => navigate(`/browse/year/${stepYear(YEARS, year, dir)}`)

  useKeys(e => {
    const k = e.key
    if (k === 'q' || k === 'Q') goYear(-1)
    else if (k === 'e' || k === 'E') goYear(1)
    else if (k === 't' || k === 'T') navigate('/training')
    else if (k === 'Escape') navigate('/home')
    else if (k === 'Enter') { e.preventDefault(); play(index) }
    else if (k.startsWith('Arrow')) { e.preventDefault(); setIndex(i => moveInGrid(i, moments.length, 2, k as Arrow)) }
  })

  return (
    <MenuShell activeTab="year" title={`Iconic moments · ${year}`} titleIcon={<TrophyIcon />} hints={HINTS}>
      <div className="year-bar">
        <button className="year-bar__key cond" onClick={() => goYear(-1)} aria-label="Previous year">Q ‹</button>
        {YEARS.map(y => (
          <button key={y} className={y === year ? 'year-pill year-pill--on cond' : 'year-pill cond'} onClick={() => navigate(`/browse/year/${y}`)}>{y}</button>
        ))}
        <button className="year-bar__key cond" onClick={() => goYear(1)} aria-label="Next year">› E</button>
        <span className="year-bar__summary">
          {moments.length > 0
            ? `${moments[0].tournament} · ${moments.length} moments · ${playableCount} playable`
            : 'No moments yet'}
          {scenarios.status === 'offline' && <span className="year-bar__offline"> · Backend offline</span>}
        </span>
      </div>

      {moments.length === 0 || !selected ? (
        <div className="browse-empty">
          <div className="cond browse-empty__title">No moments from {year} yet</div>
          <div>Pick <b>2022</b> to play Messi and Mbappé.</div>
        </div>
      ) : (
        <div className="browse">
          <div className="moment-grid">
            {moments.map((m, i) => (
              <MomentCard key={m.key} moment={m} state={avail[i]} selected={i === index}
                ref={el => { cardRefs.current[i] = el }}
                onClick={() => setIndex(i)} onDoubleClick={() => play(i)} />
            ))}
          </div>
          <MomentDetail moment={selected} state={avail[index]} scenarios={scenarios} onPlay={() => play(index)} />
        </div>
      )}
    </MenuShell>
  )
}

const TAG: Record<Availability, string> = {
  playable: 'Playable', 'coming-soon': 'Coming soon', offline: 'Backend offline', loading: 'Loading…',
}

const MomentCard = forwardRef<HTMLButtonElement, {
  moment: Moment; state: Availability; selected: boolean; onClick: () => void; onDoubleClick: () => void
}>(function MomentCard({ moment: m, state, selected, onClick, onDoubleClick }, ref) {
  const tagClass = state === 'playable' ? (selected ? 'tag tag--playable-inv' : 'tag tag--playable') : 'tag tag--soon'
  return (
    <Card ref={ref} selected={selected} dimmed={state === 'coming-soon' && !selected} onClick={onClick} onDoubleClick={onDoubleClick}>
      <CardArt minute={m.minute} run={m.art.run} end={m.art.end} inverted={selected} />
      <div className="card__body">
        <div className="card__title cond">{m.title}</div>
        <div className="card__meta"><Flag code={m.flag} />{m.cardMeta}</div>
        <span className={tagClass}>{TAG[state].toUpperCase()}</span>
      </div>
    </Card>
  )
})

function MomentDetail({ moment: m, state, scenarios, onPlay }: {
  moment: Moment; state: Availability; scenarios: ScenariosState; onPlay: () => void
}) {
  const scenario = m.scenarioId && scenarios.status === 'ready' ? scenarios.byId[m.scenarioId] : undefined
  const moves = scenario ? moveChips(scenario.pro_actions) : (m.sampleMoves ?? [])
  const best = YOUR_BEST[m.key]
  const playable = state === 'playable'
  return (
    <section className="detail" aria-live="polite">
      <span className={playable ? 'status-pill status-pill--live' : 'status-pill'}>
        <span className="status-pill__dot" />{playable ? 'Playable now' : TAG[state]}
      </span>
      <div className="detail__title cond">{scenario?.title ?? m.title}</div>
      <div className="detail__meta"><Flag code={m.flag} />{m.detailMeta}</div>
      <div className="detail__minute">
        <div className="detail__minute-label cond">Minute</div>
        <div className="detail__minute-value cond">{m.minute}</div>
      </div>
      <div className="detail__rule" />
      <div className="detail__stats">
        <Radar axes={m.radar} />
        <div className="detail__side">
          {moves.length > 0 && <>
            <div className="detail__label cond">Moves you'll make</div>
            <div className="detail__chips">{moves.map(x => <Chip key={x}>{x}</Chip>)}</div>
          </>}
          <div className="detail__tiles">
            <StatTile label="Difficulty" value={`${m.difficulty}/5`} accent="var(--lime)" />
            <StatTile label="Your best" value={best ?? '–'} accent="var(--mint)" />
          </div>
        </div>
      </div>
      <div className="detail__actions">
        <PillButton className="detail__play" disabled={!playable} onClick={onPlay}>▶ Play this moment</PillButton>
        <PillButton variant="secondary" disabled={!playable} title="Arrives with the Game page">Watch pro run</PillButton>
      </div>
    </section>
  )
}
