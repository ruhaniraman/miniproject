import './game.css'
import { useEffect, useRef, useState } from 'react'
import { Navigate, useNavigate, useParams } from 'react-router-dom'
import type { ProAction, Scenario } from '../api'
import { Stage } from '../components/Stage'
import { momentByScenario, type Moment } from '../data/moments'
import { GameScene } from '../game/scene'
import { useKeys } from '../hooks/useKeys'
import { useScenario } from '../hooks/useScenario'
import { actionLabel } from '../logic'
import { credit, FULL_POWER, LATEST_S, movePercent } from '../scoring'
import { say } from '../session/audio'
import { loadPrefs, savePrefs, type CameraMode, type PlayMode } from '../session/prefs'
import { useSession } from '../session/SessionProvider'

const HOW_TO: Record<string, string> = {
  touch: 'Small tap: swing your right foot forward a little',
  turn: 'Twist your leg outward: drag the ball across',
  ground_shot: 'Short, sharp swing through the ball along the ground',
  volley: 'Full swing: hit the ball in the air with your right leg',
  run: 'Run on the spot',
}
const NEXT_LEAD_S = 1.25 // DESIGN.md: show NEXT MOVE about 1.25 s before
const SAY_LEAD_S = 0.8   // CLAUDE.md: say each move 0.8 s before the pro's time
const MISS_AFTER_S = 1.0 // show "missed" this long after the pro's time (the score still allows up to 3 s)

type Call = { text: string; kind: 'hit' | 'miss' | 'info' | 'goal'; id: number }
type MoveState = 'todo' | 'hit' | 'miss'

export function Game() {
  const { moment: id } = useParams()
  const m = momentByScenario(id)
  const session = useSession()
  const { scenario, error } = useScenario(id)
  if (!m?.play || !id) return <Navigate to="/browse/year/2022" replace />
  if (session.attempt?.scenarioId !== id) return <Navigate to={`/play/${id}/ready`} replace />
  if (!scenario) return <Stage><div className="game-loading cond">{error ?? 'Loading the moment…'}</div></Stage>
  return <GamePage moment={m} scenario={scenario} />
}

function GamePage({ moment, scenario }: { moment: Moment; scenario: Scenario }) {
  const play = moment.play!
  const navigate = useNavigate()
  const session = useSession()
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const radarRef = useRef<HTMLCanvasElement>(null)
  const fpsRef = useRef<HTMLDivElement>(null)
  const sceneRef = useRef<GameScene | null>(null)
  const startedAt = useRef<number | null>(session.attempt?.startedAt ?? null)
  startedAt.current = session.attempt?.startedAt ?? null

  const [prefs, setPrefs] = useState(loadPrefs)
  const pro = useRef([...scenario.pro_actions].sort((a, b) => a.t - b.t)).current
  const shots = pro.filter(p => FULL_POWER[p.action] !== undefined).length
  const [moves, setMoves] = useState<MoveState[]>(() => pro.map(() => 'todo'))
  const movesRef = useRef(moves); movesRef.current = moves
  const [hud, setHud] = useState({ t: -1, cam: 'PLAYER INTRO', goal: false })
  const [call, setCall] = useState<Call | null>(null)
  const callId = useRef(0)
  const spoken = useRef(new Set<number>())
  const [ending, setEnding] = useState(false)

  const show = (text: string, kind: Call['kind'], ms = 900) => {
    const id = ++callId.current
    setCall({ text, kind, id })
    setTimeout(() => setCall(c => (c?.id === id ? null : c)), ms)
  }

  // Build the 3D scene once and run the render loop.
  useEffect(() => {
    const canvas = canvasRef.current!
    const scene = new GameScene(canvas, scenario, {
      attack: play.attack, defend: play.defend, shirt: play.shirt,
      name: scenario.player.name.split(' ').pop()!.toUpperCase(), camera: loadPrefs().camera,
    }, radarRef.current?.getContext('2d'))
    sceneRef.current = scene
    let raf = 0, last = performance.now(), frames = 0, fpsT = 0, hudT = 0, wasGoal = false
    const loop = (now: number) => {
      const raw = (now - last) / 1000; last = now
      const dt = Math.min(0.05, raw)
      frames++; fpsT += raw
      if (fpsT >= 0.5 && fpsRef.current) { fpsRef.current.textContent = `${Math.round(frames / fpsT)} fps`; frames = 0; fpsT = 0 }
      const t = startedAt.current == null ? -1 : (now - startedAt.current) / 1000
      const cam = scene.render(t, dt, now)
      if (scene.goalScored && !wasGoal) { wasGoal = true; show('GOAL!', 'goal', 1800) }
      hudT += raw
      if (hudT > 0.1) { hudT = 0; setHud({ t, cam, goal: scene.goalScored }) }
      raf = requestAnimationFrame(loop)
    }
    raf = requestAnimationFrame(loop)
    return () => { cancelAnimationFrame(raf); scene.dispose(); sceneRef.current = null }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [scenario])

  // Live actions from the sensor: match each to the pro's next free move (same rules as the scorer).
  useEffect(() => session.subscribe(msg => {
    if (msg.type !== 'action') return
    const scene = sceneRef.current
    if (msg.action === 'ground_shot' || msg.action === 'volley') scene?.kick(1)
    else if (msg.action === 'touch') scene?.kick(0.5)
    let best = -1, gap = Infinity
    pro.forEach((p, i) => {
      if (movesRef.current[i] === 'hit') return
      const g = Math.abs(p.t - msg.t)
      if (credit(p.action, msg.action) && g <= LATEST_S && g < gap) { best = i; gap = g }
    })
    const label = actionLabel(msg.action).toUpperCase()
    if (best < 0) {
      show(msg.action === 'touch' ? 'TOUCH' : `EXTRA ${label}`, 'info', 700)
      return
    }
    const p = pro[best]
    const pct = movePercent(p, msg, credit(p.action, msg.action), pro.length, shots)
    const power = msg.power != null ? ` · POWER ${msg.power}` : ''
    show(`✓ ${label} ${pct}${power}`, 'hit', 1100)
    setMoves(ms => ms.map((s, i) => (i === best ? 'hit' : s)))
  }), [session, pro, shots])

  // Each frame-ish (10 Hz): voice cues, and "missed" calls.
  useEffect(() => {
    const t = hud.t
    if (t < 0) return
    pro.forEach((p, i) => {
      if (prefs.mode === 'instructed' && !spoken.current.has(i) && t >= p.t - SAY_LEAD_S && t < p.t) {
        spoken.current.add(i)
        say(actionLabel(p.action))
      }
      if (moves[i] === 'todo' && t > p.t + MISS_AFTER_S) {
        setMoves(ms => ms.map((s, j) => (j === i && s === 'todo' ? 'miss' : s)))
        show(`✗ MISSED · ${actionLabel(p.action).toUpperCase()}`, 'miss', 1000)
      }
    })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hud.t])

  // Score arrives after `result`: show it, then go to Results.
  const score = session.attempt?.score
  useEffect(() => {
    if (!score) return
    setEnding(true)
    const id = setTimeout(() => navigate(`/play/${scenario.id}/results`, { replace: true }), 2600)
    return () => clearTimeout(id)
  }, [score, navigate, scenario.id])

  const setCamera = (c: CameraMode) => { setPrefs(savePrefs({ camera: c })); sceneRef.current?.setCamera(c) }
  const setMode = (mode: PlayMode) => setPrefs(savePrefs({ mode }))
  useKeys(e => {
    const k = e.key.toLowerCase()
    if (k === '1') setCamera('broadcast')
    else if (k === '2') setCamera('chase')
    else if (k === '3') setCamera('pov')
    else if (k === 'i') setMode('instructed')
    else if (k === 'u') setMode('free')
    else if ((k === 'enter' || k === 'escape') && score) navigate(`/play/${scenario.id}/results`, { replace: true })
  })

  // HUD values
  const t = Math.max(0, hud.t)
  const clock = play.clockStart + Math.floor(t)
  const [home, away] = play.home === 'attack' ? [play.attack, play.defend] : [play.defend, play.attack]
  const sc = [...play.scoreBefore] as [number, number]
  if (hud.goal) sc[play.home === 'attack' ? 0 : 1]++
  const nextIdx = moves.findIndex(s => s === 'todo')
  const next: ProAction | undefined = pro[nextIdx]
  const showNext = prefs.mode === 'instructed' && next && hud.t >= 0 && hud.t >= next.t - NEXT_LEAD_S
  const failed = session.state === 'idle' && startedAt.current != null && !score
  const sensorAge = session.sensor ? (performance.now() - session.sensor.at) / 1000 : Infinity
  const leg = session.sensor ? Math.min(100, (session.sensor.accel / 8) * 100) : 0

  return (
    <Stage background={false}>
      <canvas ref={canvasRef} className="game-canvas" width={1280} height={720} />
      <div className="game-vignette" />

      <div className="scorebug">
        <div className="scorebug__clock">{String(Math.floor(clock / 60)).padStart(2, '0')}:{String(clock % 60).padStart(2, '0')}</div>
        <div className="scorebug__team">{home}<span className={`kitbar kitbar--${home}`} /></div>
        <div className="scorebug__score">{sc[0]} – {sc[1]}</div>
        <div className="scorebug__team scorebug__team--end">{away}<span className={`kitbar kitbar--${away}`} /></div>
      </div>

      <div className="game-tr">
        <div className="game-chip">{hud.cam}</div>
        <div ref={fpsRef} className="game-chip game-chip--fps">-- fps</div>
        {hud.t >= 0 && sensorAge > 2 && <div className="game-chip game-chip--warn">NO SENSOR DATA</div>}
        <div className="game-chip game-chip--mode">{prefs.mode === 'instructed' ? 'I · INSTRUCTED' : 'U · FREE PLAY'}</div>
      </div>

      {showNext && next && (
        <div className="next-move">
          <div className="next-move__label">NEXT MOVE</div>
          <div className="next-move__action">{actionLabel(next.action).toUpperCase()}</div>
          <div className="next-move__how">{HOW_TO[next.action]}</div>
          <div className="next-move__bar"><div style={{ width: `${Math.max(0, Math.min(100, ((next.t - hud.t) / NEXT_LEAD_S) * 100))}%` }} /></div>
        </div>
      )}

      {call && <div key={call.id} className={`game-call game-call--${call.kind}`}>{call.text}</div>}

      {hud.t < 0 && !ending && <div className="game-center cond">Get ready…</div>}
      {ending && score && (
        <div className="fulltime">
          <div className="cond fulltime__label">Full time</div>
          <div className="cond fulltime__score">{score.total}</div>
          <div className="fulltime__sub">Loading your results…</div>
        </div>
      )}
      {failed && (
        <div className="fulltime">
          <div className="cond fulltime__label">Attempt stopped</div>
          <div className="fulltime__sub">The backend ended the attempt without a score.</div>
          <button className="pill pill--primary pill--round cond" onClick={() => navigate(`/play/${scenario.id}/ready`)}><span className="pill__key">↵</span>Try again</button>
        </div>
      )}

      <div className="lower-third">
        <div className={`lower-third__num kit-${play.attack}`}>{play.shirt}</div>
        <div className="lower-third__body">
          <div className="lower-third__name">
            <span>{scenario.player.name.split(' ').pop()!.toUpperCase()}</span>
            <span className="lower-third__you">YOU</span>
            <span className="lower-third__player">{session.attempt?.playerName}</span>
          </div>
          <div className="lower-third__leg" title="Live leg sensor"><div style={{ width: `${leg}%` }} /></div>
        </div>
      </div>

      <canvas ref={radarRef} className="game-radar" width={168} height={108} />

      {prefs.mode === 'instructed' && (
        <div className="move-strip">
          {pro.map((p, i) => (
            <div key={i} className={`move-strip__item move-strip__item--${i === nextIdx ? 'cur' : moves[i]}`}>
              {moves[i] === 'hit' ? '✓ ' : moves[i] === 'miss' ? '✗ ' : ''}{actionLabel(p.action).toUpperCase()}
            </div>
          ))}
        </div>
      )}
      <div className="game-keys">1 2 3 camera · I / U mode</div>
    </Stage>
  )
}
