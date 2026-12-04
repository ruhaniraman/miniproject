import { useEffect, useState } from 'react'
import { fetchHealth, type Health } from '../api'

/** Polls GET /health every 2 s for the sensor dot. */
export function useHealth(intervalMs = 2000) {
  const [health, setHealth] = useState<Health | null>(null)
  const [error, setError] = useState(false)
  useEffect(() => {
    let alive = true
    const ctrl = new AbortController()
    const tick = () =>
      fetchHealth(ctrl.signal)
        .then(h => { if (alive) { setHealth(h); setError(false) } })
        .catch(() => { if (alive) { setHealth(null); setError(true) } })
    tick()
    const id = setInterval(tick, intervalMs)
    return () => { alive = false; ctrl.abort(); clearInterval(id) }
  }, [intervalMs])
  return { health, error }
}
