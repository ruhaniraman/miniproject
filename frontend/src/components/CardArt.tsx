// Generic card art: a pitch strip, the minute big in the background and a glowing run line.
// No player photos (DESIGN.md section 7). Copied from the browse-year cards.
export interface CardArtProps {
  minute: string
  /** SVG path in a 150×96 box, ending at the dot. */
  run: string
  end: [number, number]
  /** Inverted colours for a selected (lime) card. */
  inverted?: boolean
}

export function CardArt({ minute, run, end, inverted }: CardArtProps) {
  const ink = inverted ? '#0B1222' : '#fff'
  const lines = inverted ? 'rgba(11,18,34,.5)' : 'rgba(255,255,255,.35)'
  const runColour = inverted ? '#0B1222' : '#B8F01E'
  return (
    <svg width="118" height="76" viewBox="0 0 150 96" aria-hidden="true" style={{ flex: 'none' }}>
      <rect width="150" height="96" fill={inverted ? 'rgba(11,18,34,.12)' : '#123A22'} />
      <rect x="6" y="6" width="138" height="84" fill="none" stroke={lines} strokeWidth="1.5" />
      <line x1="75" y1="6" x2="75" y2="90" stroke={lines} strokeWidth="1.5" />
      <rect x="118" y="26" width="26" height="44" fill="none" stroke={lines} strokeWidth="1.5" />
      <text x="12" y="84" fontFamily="Barlow Condensed" fontWeight="800" fontSize="56" fill={ink} fillOpacity={inverted ? '.18' : '.14'}>{minute}</text>
      <path d={run} fill="none" stroke={runColour} strokeWidth="9" strokeOpacity=".18" strokeLinecap="round" />
      <path d={run} fill="none" stroke={runColour} strokeWidth="2.5" strokeDasharray="5 4" />
      <circle cx={end[0]} cy={end[1]} r="4" fill={ink} />
    </svg>
  )
}
