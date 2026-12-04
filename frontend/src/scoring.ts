// A copy of P4's matching in backend/scoring/score.py, so the move-by-move rows on screen
// agree with the backend's score. The backend's total is always the one shown as the score.
import type { ActionName, ProAction, UserAction } from './api'

export const SEQUENCE = 50, TIMING = 30, POWER = 20
export const PERFECT_S = 0.4
export const LATEST_S = 3.0
export const WRONG_SHOT = 0.5
export const FULL_POWER: Partial<Record<ActionName, number>> = { volley: 80, ground_shot: 50 }

type Act = Pick<UserAction, 't' | 'action' | 'power'>

export const timingShare = (gap: number) => Math.min(1, Math.max(0, (LATEST_S - gap) / (LATEST_S - PERFECT_S)))

export function credit(pro: ActionName, user: ActionName): number {
  if (pro === user) return 1
  return FULL_POWER[pro] !== undefined && FULL_POWER[user] !== undefined ? WRONG_SHOT : 0
}

export interface Match { pro: number; user: number; credit: number }

/** Pairs pro and user actions in order, most credit first, then best timing (same as _match). */
export function matchActions(pro: ProAction[], user: Act[]): Match[] {
  type Cell = [number, number, Match[]]
  const best: Cell[][] = Array.from({ length: pro.length + 1 }, () => Array.from({ length: user.length + 1 }, () => [0, 0, []] as Cell))
  const better = (a: Cell, b: Cell) => (a[0] !== b[0] ? a[0] > b[0] : a[1] > b[1]) ? a : b
  for (let i = 1; i <= pro.length; i++) {
    for (let j = 1; j <= user.length; j++) {
      // Python's max() keeps the first of equal options: skip-pro, then skip-user, then match.
      let cell = best[i - 1][j]
      cell = better(best[i][j - 1], cell)
      const p = pro[i - 1], u = user[j - 1]
      const gap = Math.abs(p.t - u.t), c = credit(p.action, u.action)
      if (c && gap <= LATEST_S) {
        const [tot, tim, m] = best[i - 1][j - 1]
        cell = better([tot + c, tim + c * timingShare(gap), [...m, { pro: i - 1, user: j - 1, credit: c }]], cell)
      }
      best[i][j] = cell
    }
  }
  return best[pro.length][user.length][2]
}

/** One pro move's points as a percentage of what it was worth (sequence + timing + power). */
export function movePercent(pro: ProAction, user: Act, c: number, moves: number, shots: number): number {
  const isShot = FULL_POWER[pro.action] !== undefined
  const worth = (SEQUENCE + TIMING) / moves + (isShot ? POWER / shots : 0)
  let got = (SEQUENCE / moves) * c + (TIMING / moves) * c * timingShare(Math.abs(user.t - pro.t))
  if (isShot) got += (POWER / shots) * c * Math.min(1, Math.max(0, user.power ?? 0) / FULL_POWER[pro.action]!)
  return Math.round((100 * got) / worth)
}

export interface MoveRow { pro: ProAction; user?: Act; credit: number; percent: number | null; gap: number | null }

/** One row per pro move, for Results and for the in-game checklist. */
export function moveRows(proIn: ProAction[], userIn: Act[]): MoveRow[] {
  const pro = [...proIn].sort((a, b) => a.t - b.t)
  const user = [...userIn].sort((a, b) => a.t - b.t)
  const shots = pro.filter(p => FULL_POWER[p.action] !== undefined).length
  const matches = matchActions(pro, user)
  return pro.map((p, i) => {
    const m = matches.find(x => x.pro === i)
    if (!m) return { pro: p, credit: 0, percent: null, gap: null }
    const u = user[m.user]
    return { pro: p, user: u, credit: m.credit, percent: movePercent(p, u, m.credit, pro.length, shots), gap: u.t - p.t }
  })
}

export function tier(total: number): string {
  if (total >= 90) return 'Legendary'
  if (total >= 75) return 'World class'
  if (total >= 55) return 'Pro'
  if (total >= 35) return 'Academy'
  return 'Sunday league'
}
