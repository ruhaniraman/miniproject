import { Link, useLocation } from 'react-router-dom'
import { Stage } from '../components/Stage'

/** Stand-in for pages that aren't built yet, so every tab and button has somewhere to go. */
export function Placeholder({ name }: { name: string }) {
  const { pathname } = useLocation()
  return (
    <Stage>
      <div style={{ position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 14 }}>
        <div className="cond" style={{ fontWeight: 800, fontSize: 48 }}>{name}</div>
        <div style={{ color: 'var(--text-3)', fontSize: 16 }}>Not built yet · {pathname}</div>
        <Link to="/browse/year/2022" className="cond" style={{ fontWeight: 700, fontSize: 22, padding: '8px 16px', background: 'var(--lime)', color: 'var(--navy)' }}>Browse by year</Link>
      </div>
    </Stage>
  )
}
