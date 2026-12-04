import type { ReactNode } from 'react'

/** Small condensed label; lime when on. */
export function Chip({ on, children }: { on?: boolean; children: ReactNode }) {
  return <span className={on ? 'chip chip--on cond' : 'chip cond'}>{children}</span>
}
