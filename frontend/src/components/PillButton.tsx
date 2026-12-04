import type { ButtonHTMLAttributes } from 'react'

interface PillButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary'
  /** Rounded style from DESIGN.md section 4: lime gradient, glow and a key circle (e.g. "↵"). */
  keyCap?: string
}

export function PillButton({ variant = 'primary', keyCap, className = '', children, ...rest }: PillButtonProps) {
  const cls = ['pill', `pill--${variant}`, keyCap && 'pill--round', 'cond', className].filter(Boolean).join(' ')
  return (
    <button type="button" className={cls} {...rest}>
      {keyCap && <span className="pill__key" aria-hidden="true">{keyCap}</span>}
      {children}
    </button>
  )
}
