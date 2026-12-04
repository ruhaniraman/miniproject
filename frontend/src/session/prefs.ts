import type { Level } from '../api'

export type PlayMode = 'instructed' | 'free'
export type CameraMode = 'broadcast' | 'chase' | 'pov'

export interface Prefs { name: string; level: Level; mode: PlayMode; camera: CameraMode }

const KEY = 'dribbl.prefs'
const DEFAULTS: Prefs = { name: 'Guest', level: 'intermediate', mode: 'instructed', camera: 'broadcast' }

export function loadPrefs(): Prefs {
  try { return { ...DEFAULTS, ...JSON.parse(localStorage.getItem(KEY) ?? '{}') } } catch { return DEFAULTS }
}
export function savePrefs(p: Partial<Prefs>): Prefs {
  const next = { ...loadPrefs(), ...p }
  localStorage.setItem(KEY, JSON.stringify(next))
  return next
}
