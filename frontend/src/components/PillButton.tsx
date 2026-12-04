import type { ButtonHTMLAttributes } from 'react'

interface PillButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary'
  /** Section 4 style: lime gradient, glow and a ↵ circle. Browse by year uses the flat style. */
  prominent?: boolean
}

export function PillButton({ variant = 'primary', prominent, className = '', children, ...rest }: PillButtonProps) {
  const cls = ['pill', `pill--${variant}`, prominent && 'pill--prominent', 'cond', className].filter(Boolean).join(' ')
  return (
    <button type="button" className={cls} {...rest}>
      {children}
      {prominent && variant === 'primary' && <span className="pill__enter" aria-hidden="true">↵</span>}
    </button>
  )
}
