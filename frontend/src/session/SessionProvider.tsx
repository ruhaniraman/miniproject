// One WebSocket for the whole app, so no message is lost while pages change.
// It keeps the backend state and the current attempt (actions, score, tips) for Pre-match, Game and Results.
import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { fetchTips, WS_URL, type Breakdown, type Level, type UserAction, type WsMessage } from '../api'
import { beep } from './audio'

export type BackendState = 'idle' | 'countdown' | 'attempt' | 'result'

export interface Attempt {
  scenarioId: string
  playerName: string
  level: Level
  /** performance.now() at the first `attempt` message: t = 0. */
  startedAt: number | null
  actions: UserAction[]
  score: { total: number; breakdown: Breakdown } | null
  /** null = loading or hidden (DESIGN.md: hide the tips on any error). */
  tips: string[] | null
}

export interface Session {
  connected: boolean
  state: BackendState
  secondsLeft: number
  attempt: Attempt | null
  /** Latest accel_mag (g) and when it came, for the leg meter and "no sensor" warnings. */
  sensor: { accel: number; at: number } | null
  /** Called by Pre-match just before POST /session/start. */
  beginAttempt: (scenarioId: string, playerName: string, level: Level) => void
  /** Every raw WebSocket message, for pages that react to single events (calls in the game). */
  subscribe: (fn: (m: WsMessage) => void) => () => void
}

const Ctx = createContext<Session | null>(null)

export function useSession(): Session {
  const s = useContext(Ctx)
  if (!s) throw new Error('useSession outside SessionProvider')
  return s
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [connected, setConnected] = useState(false)
  const [state, setState] = useState<BackendState>('idle')
  const [secondsLeft, setSecondsLeft] = useState(0)
  const [attempt, setAttempt] = useState<Attempt | null>(null)
  const [sensor, setSensor] = useState<Session['sensor']>(null)
  const listeners = useRef(new Set<(m: WsMessage) => void>())
  const stateRef = useRef<BackendState>('idle')

  useEffect(() => {
    let ws: WebSocket | null = null
    let retry: ReturnType<typeof setTimeout> | undefined
    let closed = false
    let tipsCtrl: AbortController | null = null

    const handle = (m: WsMessage) => {
      listeners.current.forEach(fn => fn(m))
      if (m.type === 'sensor') { setSensor({ accel: m.accel_mag, at: performance.now() }); return }
      if (m.type === 'state') {
        const prev = stateRef.current
        stateRef.current = m.state
        setState(m.state)
        setSecondsLeft(m.seconds_left)
        if (m.state === 'countdown') {
          beep(660, 0.15)
          if (prev !== 'countdown') {
            // A new attempt: clear the last one's actions, score and tips.
            tipsCtrl?.abort()
            setAttempt(a => a && { ...a, startedAt: null, actions: [], score: null, tips: null })
          }
        }
        if (m.state === 'attempt' && prev !== 'attempt') {
          beep(990, 0.4)
          // The first `attempt` message is t = 0; later ones must not restart the clock.
          setAttempt(a => a && { ...a, startedAt: performance.now() })
        }
        return
      }
      if (m.type === 'action') {
        const { type: _t, ...action } = m
        setAttempt(a => a && { ...a, actions: [...a.actions, action] })
        return
      }
      if (m.type === 'score') {
        setAttempt(a => a && { ...a, score: { total: m.total, breakdown: m.breakdown } })
        tipsCtrl = new AbortController()
        fetchTips(tipsCtrl.signal)
          .then(tips => setAttempt(a => a && { ...a, tips: Array.isArray(tips) && tips.length ? tips.map(String).slice(0, 3) : null }))
          .catch(() => setAttempt(a => a && { ...a, tips: null }))
      }
    }

    const connect = () => {
      ws = new WebSocket(WS_URL)
      ws.onopen = () => setConnected(true)
      ws.onmessage = e => { try { handle(JSON.parse(e.data)) } catch { /* ignore bad messages */ } }
      ws.onclose = () => {
        setConnected(false)
        if (!closed) retry = setTimeout(connect, 1000) // CLAUDE.md: reconnect after about 1 s
      }
    }
    connect()
    return () => { closed = true; clearTimeout(retry); ws?.close(); tipsCtrl?.abort() }
  }, [])

  const beginAttempt = (scenarioId: string, playerName: string, level: Level) =>
    setAttempt({ scenarioId, playerName, level, startedAt: null, actions: [], score: null, tips: null })

  const subscribe = (fn: (m: WsMessage) => void) => {
    listeners.current.add(fn)
    return () => { listeners.current.delete(fn) }
  }

  return (
    <Ctx.Provider value={{ connected, state, secondsLeft, attempt, sensor, beginAttempt, subscribe }}>
      {children}
    </Ctx.Provider>
  )
}
