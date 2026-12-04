/** White box with a coloured top border, a small label and a big number. */
export function StatTile({ label, value, accent = 'var(--lime)' }: { label: string; value: string | number; accent?: string }) {
  return (
    <div className="stat-tile" style={{ borderTopColor: accent }}>
      <div className="stat-tile__label cond">{label}</div>
      <div className="stat-tile__value cond">{value}</div>
    </div>
  )
}
