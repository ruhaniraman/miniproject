import { useEffect, useState, type ReactNode } from 'react'

export const STAGE_W = 1280
export const STAGE_H = 720

/** The 1280×720 design stage, scaled to fit the window at 16:9 with letterboxing. */
export function Stage({ children, background = true }: { children: ReactNode; background?: boolean }) {
  const [scale, setScale] = useState(1)
  useEffect(() => {
    const fit = () => setScale(Math.min(window.innerWidth / STAGE_W, window.innerHeight / STAGE_H))
    fit()
    window.addEventListener('resize', fit)
    return () => window.removeEventListener('resize', fit)
  }, [])
  return (
    <div className="stage-viewport">
      <div className={background ? 'stage stage--stadium' : 'stage'} style={{ transform: `translate(-50%, -50%) scale(${scale})` }}>
        {background && <div className="stage__wash" />}
        {children}
      </div>
    </div>
  )
}
