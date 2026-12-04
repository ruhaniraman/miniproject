import './pre-match.css'
import { useEffect, useState } from 'react'
import { Link, Navigate, useNavigate, useParams } from 'react-router-dom'
import { LEVELS, sensorIsLive, startSession, type Level } from '../api'
import { Chip } from '../components/Chip'
import { Flag } from '../components/Flag'
import { Stage } from '../components/Stage'
import { momentByScenario } from '../data/moments'
import { useHealth } from '../hooks/useHealth'
import { useKeys } from '../hooks/useKeys'
import { useScenario } from '../hooks/useScenario'
import { actionLabel, moveChips } from '../logic'
import { unlockAudio } from '../session/audio'
import { loadPrefs, savePrefs, type CameraMode } from '../session/prefs'
import { useSession } from '../session/SessionProvider'

const CAMERAS: { id: CameraMode; label: string }[] = [
  { id: 'broadcast', label: 'Broadcast camera' }, { id: 'chase', label: 'Chase camera' }, { id: 'pov', label: 'POV camera' },
]
const LEVEL_HELP: Record<Level, string> = {
  beginner: 'gentle or new players', intermediate: 'most players', advanced: 'strong kickers',
}

export function PreMatch() {
  const { moment: id } = useParams()
  const m = momentByScenario(id)
  if (!m?.play || !id) return <Navigate to="/browse/year/2022" replace />
  return <PreMatchPage id={id} />
}

function PreMatchPage({ id }: { id: string }) {
  const m = momentByScenario(id)!
  const play = m.play!
  const navigate = useNavigate()
  const session = useSession()
  const { scenario, error: loadError } = useScenario(id)
  const { health, error: backendDown } = useHealth()
  const [prefs, setPrefs] = useState(loadPrefs)
  const [starting, setStarting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const mine = session.attempt?.scenarioId === id
  const counting = mine && session.state === 'countdown'
  // The first `attempt` message is t = 0: hand over to the game straight away.
  useEffect(() => {
    if (mine && session.state === 'attempt' && session.attempt?.startedAt != null) navigate(`/play/${id}`, { replace: true })
  }, [mine, session.state, session.attempt?.startedAt, id, navigate])

  const update = (p: Partial<typeof prefs>) => setPrefs(savePrefs(p))

  const start = async () => {
    if (starting || counting) return
    const name = prefs.name.trim() || 'Guest'
    unlockAudio() // browsers only allow sound after a key press or click
    setError(null)
    setStarting(true)
    session.beginAttempt(id, name, prefs.level)
    try {
      await startSession(id, name, prefs.level)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setStarting(false)
    }
  }

  useKeys(e => {
    const k = e.key.toLowerCase()
    if (k === 'enter') { e.preventDefault(); void start() }
    else if (k === 'escape' && !counting) navigate('/browse/year/2022')
    else if (k === 'i') update({ mode: 'instructed' })
    else if (k === 'u') update({ mode: 'free' })
    else if (k === '1' || k === '2' || k === '3') update({ camera: CAMERAS[+k - 1].id })
    else if (k === 'b') update({ level: 'beginner' })
    else if (k === 'm') update({ level: 'intermediate' })
    else if (k === 'a') update({ level: 'advanced' })
  })

  const moves = scenario ? moveChips(scenario.pro_actions) : []
  const first = scenario ? [...scenario.pro_actions].sort((a, b) => a.t - b.t)[0] : undefined
  const sensorLive = sensorIsLive(health)
  const secs = counting ? session.secondsLeft : 3
  const ring = counting ? (secs / 3) : 1

  return (
    <Stage background={false}>
      <div className="pm-bg"><div className="pm-shade" /></div>
      <div className="pm-brand">
        <img src="/brand/dribbl-logo-lime-transparent.svg" width={56} height={56} alt="dribbl" />
        <span className="cond pm-brand__label">Get ready</span>
      </div>

      <section className="pm-left">
        <span className="pm-pill">● {play.pill}</span>
        <h1 className="cond pm-title">{scenario?.title ?? m.title}</h1>
        <div className="pm-meta">
          <Flag code={play.flags[0]} /> {play.scoreLine} <Flag code={play.flags[1]} /> · you are No. {play.shirt}
        </div>
        <div className="cond pm-label">Moves you'll make</div>
        <div className="pm-chips">{moves.map(x => <Chip key={x}>{x}</Chip>)}</div>

        <div className="pm-chips pm-chips--options">
          <button onClick={() => update({ mode: prefs.mode === 'instructed' ? 'free' : 'instructed' })}>
            <Chip on>{prefs.mode === 'instructed' ? 'Instructed' : 'Free play'}</Chip>
          </button>
          <button onClick={() => update({ camera: CAMERAS[(CAMERAS.findIndex(c => c.id === prefs.camera) + 1) % 3].id })}>
            <Chip>{CAMERAS.find(c => c.id === prefs.camera)!.label}</Chip>
          </button>
          <Chip>Right leg</Chip>
        </div>

        <form className="pm-player" onSubmit={e => { e.preventDefault(); void start() }}>
          <label className="pm-player__name">
            <span className="cond pm-label">Player</span>
            <input value={prefs.name} maxLength={30} onChange={e => update({ name: e.target.value })} aria-label="Player name" />
          </label>
          <div>
            <span className="cond pm-label">Level · {LEVEL_HELP[prefs.level]}</span>
            <div className="pm-levels">
              {LEVELS.map(l => (
                <button type="button" key={l} onClick={() => update({ level: l })} className={l === prefs.level ? 'pm-level pm-level--on cond' : 'pm-level cond'}>
                  <u>{l[0]}</u>{l.slice(1)}
                </button>
              ))}
            </div>
          </div>
        </form>

        <div className="pm-tip"><b>Coach's tip:</b> {play.tip}</div>
      </section>

      <div className="pm-ring">
        <svg width="340" height="340" viewBox="0 0 340 340" aria-hidden="true" style={{ position: 'absolute', inset: 0 }}>
          <circle cx="170" cy="170" r="150" fill="rgba(5,8,15,.55)" stroke="rgba(255,255,255,.15)" strokeWidth="10" />
          <circle cx="170" cy="170" r="150" fill="none" stroke="#B8F01E" strokeWidth="10" strokeDasharray="942"
            strokeDashoffset={942 * (1 - ring)} strokeLinecap="round" transform="rotate(-90 170 170)" style={{ transition: 'stroke-dashoffset .9s linear' }} />
        </svg>
        {counting
          ? <div key={secs} className="cond pm-ring__num">{secs}</div>
          : <button className="cond pm-ring__go" onClick={() => void start()} disabled={starting}>
              {starting ? '…' : <>Press<br /><span>↵</span><br />to kick off</>}
            </button>}
      </div>
      <div className="cond pm-under">{counting ? 'Stand on the marker' : 'Stand on the marker, then press ↵'}</div>
      <div className="pm-under2">
        {error ?? loadError ?? (counting
          ? `Kick-off in ${secs} second${secs === 1 ? '' : 's'} · the first move is a ${first ? actionLabel(first.action).toUpperCase() : '…'}`
          : `${prefs.mode === 'instructed' ? 'Instructed: we call out every move' : 'Free play: no hints'} · keys I / U, 1 2 3, B M A`)}
      </div>

      <footer className="pm-foot">
        <span className="pm-sensor">
          <span className="pm-sensor__dot" style={{ background: sensorLive ? 'var(--lime)' : 'var(--red)' }} />
          {backendDown ? 'Backend offline: start the server on this laptop'
            : sensorLive ? `Leg sensor connected · 500 Hz · ${Math.round(health!.packet_rate)} packets/s`
            : 'No sensor data: check the leg sensor is on and on the hotspot'}
        </span>
        <Link to="/browse/year/2022" className="pill pill--secondary pill--round cond" style={{ marginLeft: 'auto' }}>
          <span className="pill__key">Esc</span>Back
        </Link>
      </footer>
    </Stage>
  )
}
