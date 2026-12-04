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
  frames: unknown[]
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
