import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { useHealth } from '../hooks/useHealth'
import { sensorIsLive } from '../api'
import { useMyBest } from '../hooks/useMyBest'
import { BackArrowIcon, ShieldIcon } from './icons'
import { KeyHints, type KeyHintProps } from './KeyHint'
import { Tabs, type TabId } from './Tabs'

interface MenuShellProps {
  activeTab?: TabId
  title: ReactNode
  titleIcon?: ReactNode
  backTo?: string
  backLabel?: string
  hints: KeyHintProps[]
  children: ReactNode
}

/** Identity bar, tabs, header strip, content panel and key hints (DESIGN.md section 3). */
export function MenuShell({ activeTab, title, titleIcon, backTo = '/home', backLabel = 'Back to home', hints, children }: MenuShellProps) {
  return (
    <>
      <IdentityBar />
      <Tabs active={activeTab} />
      <header className="header-strip">
        <Link to={backTo} className="header-strip__back cond"><BackArrowIcon />{backLabel}</Link>
        <h1 className="header-strip__title cond">{titleIcon}{title}</h1>
      </header>
      <main className="content-panel">{children}</main>
      <KeyHints hints={hints} />
    </>
  )
}

function IdentityBar() {
  const { health, error } = useHealth()
  const live = sensorIsLive(health)
  const me = useMyBest()
  const status = error ? 'Backend offline' : live ? 'Right-leg sensor · 500 Hz' : 'No sensor data'
  return (
    <div className="identity-bar">
      <div className="identity-bar__brand">
        <img src="/brand/dribbl-logo-lime-transparent.svg" width={56} height={56} alt="dribbl" />
        <div>
          <div className="cond identity-bar__name">Iconic moments</div>
          <div className="identity-bar__tagline">Relive football's greatest seconds</div>
        </div>
      </div>
      <div className="identity-bar__slash" />
      <div className="identity-bar__status">
        <span className="sensor-status">
          <span className="sensor-status__dot" style={{ background: live ? 'var(--lime)' : 'var(--red)' }} />
          {status}
        </span>
        <span className="cond identity-bar__best">Best {me.best ?? '–'}</span>
        <span className="cond identity-bar__player">Player: {me.name}</span>
      </div>
      <div className="identity-bar__shield"><ShieldIcon /></div>
    </div>
  )
}
