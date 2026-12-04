// Up to 3 tips (DESIGN.md section 4 and pages/results-tips-states):
// tip 1 = "Biggest fix" with a crimson edge, then two numbered tips; a perfect attempt = one lime box;
// on error or no tips the whole section hides. Rendered as plain text, never HTML.
export const PERFECT_TIP = 'Great, you matched the pro!'

export function CoachTips({ tips }: { tips: string[] | null }) {
  if (!tips || tips.length === 0) return null
  if (tips.length === 1 && tips[0] === PERFECT_TIP) {
    return (
      <section className="tips">
        <div className="cond tips__title">Coach's tips</div>
        <div className="tips__perfect">{tips[0]}</div>
      </section>
    )
  }
  const [first, ...rest] = tips
  return (
    <section className="tips">
      <div className="cond tips__title">Coach's tips</div>
      <div className="tips__first">
        <div className="cond tips__first-label">Biggest fix</div>
        <div className="tips__first-text">{first}</div>
      </div>
      {rest.map((t, i) => (
        <div key={i} className="tips__item"><span className="tips__num">{i + 2}</span><span className="tips__text">{t}</span></div>
      ))}
    </section>
  )
}
