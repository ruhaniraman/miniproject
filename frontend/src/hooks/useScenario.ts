import { useEffect, useState } from 'react'
import { fetchScenario, type Scenario } from '../api'

const cache = new Map<string, Scenario>()

/** One full scenario (frames and pro_actions), cached for the whole session. */
export function useScenario(id: string | undefined) {
  const [scenario, setScenario] = useState<Scenario | null>(id ? cache.get(id) ?? null : null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    if (!id || cache.has(id)) { setScenario(id ? cache.get(id)! : null); return }
    const ctrl = new AbortController()
    fetchScenario(id, ctrl.signal)
      .then(s => { cache.set(id, s); setScenario(s); setError(null) })
      .catch(e => { if (!ctrl.signal.aborted) setError(String(e.message ?? e)) })
    return () => ctrl.abort()
  }, [id])
  return { scenario, error }
}
