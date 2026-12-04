import type { ScenarioFrame } from '../api'

export interface Pose { x: number; y: number }

/** Position of every player and the ball at time t, blended between the two nearest frames (10 per second). */
export function sampleFrames(frames: ScenarioFrame[], t: number): { ball: Pose; players: Map<string, Pose> } {
  const last = frames.length - 1
  const f = Math.min(Math.max(t * 10, 0), last)
  const i = Math.min(Math.floor(f), last)
  const j = Math.min(i + 1, last)
  const u = f - i
  const a = frames[i], b = frames[j]
  const lerp = (p: number, q: number) => p + (q - p) * u
  const players = new Map<string, Pose>()
  const bById = new Map(b.players.map(p => [p.id, p]))
  for (const p of a.players) {
    const q = bById.get(p.id) ?? p
    players.set(p.id, { x: lerp(p.x, q.x), y: lerp(p.y, q.y) })
  }
  return { ball: { x: lerp(a.ball[0], b.ball[0]), y: lerp(a.ball[1], b.ball[1]) }, players }
}

/** StatsBomb goal: x = 120, posts at y = 36 and 44 (7.32 m across 80 units over 68 m). */
export const isGoal = (ball: Pose) => ball.x >= 120 && Math.abs(ball.y - 40) <= 4.3
