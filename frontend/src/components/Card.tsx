import { forwardRef, type ButtonHTMLAttributes } from 'react'

interface CardProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  selected?: boolean
  dimmed?: boolean
}

/** --card background with a 1px --gold-edge border. Selected = lime with navy text. */
export const Card = forwardRef<HTMLButtonElement, CardProps>(function Card({ selected, dimmed, className = '', ...rest }, ref) {
  const cls = ['card', selected && 'card--selected', dimmed && 'card--dimmed', className].filter(Boolean).join(' ')
  return <button ref={ref} type="button" className={cls} aria-pressed={selected} {...rest} />
})
