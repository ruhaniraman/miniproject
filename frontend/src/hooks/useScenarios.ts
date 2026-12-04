import { useEffect, useState } from 'react'
import { fetchScenario, fetchScenarios, type Scenario } from '../api'

export type ScenariosState =
  | { status: 'loading' }
  | { status: 'offline' }
  | { status: 'ready'; byId: Record<string, Scenario> }

/** Loads the scenario list, then each full scenario (for pro_actions). */
export function useScenarios(): ScenariosState {
  const [state, setState] = useState<ScenariosState>({ status: 'loading' })
  useEffect(() => {
    const ctrl = new AbortController()
    fetchScenarios(ctrl.signal)
      .then(list => Promise.all(list.map(s => fetchScenario(s.id, ctrl.signal))))
      .then(full => setState({ status: 'ready', byId: Object.fromEntries(full.map(s => [s.id, s])) }))
      .catch(() => { if (!ctrl.signal.aborted) setState({ status: 'offline' }) })
    return () => ctrl.abort()
  }, [])
  return state
}
