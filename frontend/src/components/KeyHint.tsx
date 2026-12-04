export type KeyColour = 'green' | 'amber' | 'blue' | 'red'

const COLOURS: Record<KeyColour, string> = {
  green: 'var(--mint)', amber: 'var(--amber)', blue: 'var(--sky)', red: 'var(--red)',
}

export interface KeyHintProps { keys: string; label: string; colour: KeyColour }

/** Outlined key box with an italic condensed label, e.g. [↵] SELECT. */
export function KeyHint({ keys, label, colour }: KeyHintProps) {
  return (
    <span className="key-hint">
      <span className="key-hint__key" style={{ borderColor: COLOURS[colour], color: COLOURS[colour] }}>{keys}</span>
      {label}
    </span>
  )
}

export function KeyHints({ hints }: { hints: KeyHintProps[] }) {
  return <div className="key-hints cond">{hints.map(h => <KeyHint key={h.label} {...h} />)}</div>
}
