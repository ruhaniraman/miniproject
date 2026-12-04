// Talks to P3's backend (CLAUDE.md, shared contract sections 3 and 5).
// The host comes from the page's own address so phones on the hotspot work too.
export const API_BASE = `http://${location.hostname || 'localhost'}:8000`

export type ActionName = 'idle' | 'run' | 'touch' | 'turn' | 'ground_shot' | 'volley'

export interface ScenarioSummary {
  id: string
  title: string
  match: string
  player: { name: string; team: string }
  duration_s: number
}

export interface ProAction { t: number; action: ActionName; foot: 'L' | 'R' }

export interface Scenario extends ScenarioSummary {
  pitch: { length: number; width: number }
  frames: ScenarioFrame[]
  pro_actions: ProAction[]
}

export interface Health {
  model: string
  state: string
  bad_packets: number
  packet_rate: number
  received: number
  dropped: number
  last_packet_age_s: number | null
}

async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(API_BASE + path, { signal })
  if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`)
  return res.json() as Promise<T>
}

export const fetchScenarios = (signal?: AbortSignal) => getJson<ScenarioSummary[]>('/scenarios', signal)
export const fetchScenario = (id: string, signal?: AbortSignal) =>
  getJson<Scenario>(`/scenarios/${encodeURIComponent(id)}`, signal)
export const fetchHealth = (signal?: AbortSignal) => getJson<Health>('/health', signal)

/** CLAUDE.md: no sensor data when last_packet_age_s is null or above 2. */
export function sensorIsLive(h: Health | null): boolean {
  return !!h && h.last_packet_age_s !== null && h.last_packet_age_s <= 2
}

// ---- Sessions, leaderboard and the live WebSocket (contract section 5) ----

export type Level = 'beginner' | 'intermediate' | 'advanced'
export const LEVELS: Level[] = ['beginner', 'intermediate', 'advanced']

export interface ScenarioFrame {
  t: number
  ball: [number, number]
  players: { id: string; team: 'attack' | 'defend'; x: number; y: number; is_target?: boolean }[]
}

export interface Breakdown { sequence: number; timing: number; power: number }

export interface UserAction {
  t: number
  foot: 'L' | 'R'
  action: ActionName
  confidence: number
  power: number | null
}

export type WsMessage =
  | { type: 'state'; state: 'idle' | 'countdown' | 'attempt' | 'result'; seconds_left: number }
  | ({ type: 'action' } & UserAction)
  | { type: 'sensor'; foot: 'L' | 'R'; accel_mag: number }
  | { type: 'score'; total: number; breakdown: Breakdown }

export const WS_URL = `ws://${location.hostname || 'localhost'}:8000/ws`

export class StartError extends Error {
  constructor(public status: number, message: string) { super(message) }
}

/** POST /session/start. Errors: 404 unknown scenario, 409 busy, 422 bad name or level. */
export async function startSession(scenarioId: string, playerName: string, level: Level): Promise<void> {
  let res: Response
  try {
    res = await fetch(API_BASE + '/session/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ scenario_id: scenarioId, player_name: playerName, level }),
    })
  } catch {
    throw new StartError(0, "Can't reach the backend. Is the server running?")
  }
  if (res.ok) return
  const body = await res.json().catch(() => ({}))
  const detail = typeof body.detail === 'string' ? body.detail : ''
  const messages: Record<number, string> = {
    404: 'This moment is not on the backend.',
    409: 'Someone is already playing. Wait for their attempt to finish.',
    422: 'Use a name of 1 to 30 characters.',
  }
  throw new StartError(res.status, messages[res.status] ?? (detail || `Start failed (HTTP ${res.status})`))
}

export interface LeaderboardEntry { player_name: string; scenario_id: string; total: number; level?: Level }
export const fetchLeaderboard = (signal?: AbortSignal) => getJson<LeaderboardEntry[]>('/leaderboard', signal)

/** GET /debug/tips: NOT in the shared contract (agree with P3). Callers hide the tips on any error. */
export const fetchTips = (signal?: AbortSignal) => getJson<string[]>('/debug/tips', signal)
