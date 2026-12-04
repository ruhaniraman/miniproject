import type { ActionName, ProAction } from './api'

const ACTION_LABEL: Record<ActionName, string> = {
  idle: 'Idle', run: 'Run', touch: 'Touch', turn: 'Turn', ground_shot: 'Ground shot', volley: 'Volley',
}

export const actionLabel = (a: ActionName) => ACTION_LABEL[a] ?? a

/** "Touch", "Turn ×2", "Ground shot": one chip per action type, in the order they first happen. */
export function moveChips(actions: ProAction[]): string[] {
  const counts = new Map<ActionName, number>()
  for (const a of [...actions].sort((x, y) => x.t - y.t)) counts.set(a.action, (counts.get(a.action) ?? 0) + 1)
  return [...counts].map(([a, n]) => (n > 1 ? `${actionLabel(a)} ×${n}` : actionLabel(a)))
}

/** Q/E: step to the previous or next year, stopping at the ends. */
export function stepYear(years: readonly number[], current: number, dir: -1 | 1): number {
  const i = years.indexOf(current)
  if (i < 0) return years[years.length - 1]
  return years[Math.min(years.length - 1, Math.max(0, i + dir))]
}

export type Arrow = 'ArrowLeft' | 'ArrowRight' | 'ArrowUp' | 'ArrowDown'

/** Arrow-key movement in a grid of `count` items, `cols` wide. Stays put at the edges. */
export function moveInGrid(index: number, count: number, cols: number, key: Arrow): number {
  if (count === 0) return 0
  const col = index % cols
  let next = index
  if (key === 'ArrowLeft' && col > 0) next = index - 1
  if (key === 'ArrowRight' && col < cols - 1) next = index + 1
  if (key === 'ArrowUp') next = index - cols
  if (key === 'ArrowDown') next = index + cols
  return next >= 0 && next < count ? next : index
}
