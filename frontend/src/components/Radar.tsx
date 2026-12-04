// 6-axis radar with a mint fill. Geometry copied from design/pages/browse-year.html:
// a 270×210 box, centre (135,108), radius 72, rings at 1/3, 2/3 and 1, labels at radius 88.
const W = 270, H = 210, CX = 135, CY = 108, R = 72, LABEL_R = 88

export interface RadarAxis { label: string; value: number } // value 0 to 1

const point = (i: number, n: number, r: number) => {
  const a = (Math.PI * 2 * i) / n
  return [CX + r * Math.sin(a), CY - r * Math.cos(a)] as const
}
const poly = (n: number, r: (i: number) => number) =>
  Array.from({ length: n }, (_, i) => point(i, n, r(i)).map(v => v.toFixed(1)).join(',')).join(' ')

export function Radar({ axes, title }: { axes: RadarAxis[]; title?: string }) {
  const n = axes.length
  const clamp = (v: number) => Math.min(1, Math.max(0, v))
  return (
    <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={title ?? axes.map(a => `${a.label} ${Math.round(a.value * 100)}%`).join(', ')}>
      {[1 / 3, 2 / 3, 1].map(f => (
        <polygon key={f} points={poly(n, () => R * f)} fill="none" stroke="rgba(255,255,255,.22)" strokeWidth="1" />
      ))}
      {axes.map((_, i) => {
        const [x, y] = point(i, n, R)
        return <line key={i} x1={CX} y1={CY} x2={x} y2={y} stroke="rgba(255,255,255,.15)" />
      })}
      <polygon points={poly(n, i => R * clamp(axes[i].value))} fill="var(--mint)" fillOpacity=".55" stroke="var(--mint)" strokeWidth="2" />
      {axes.map((a, i) => {
        const [x, y] = point(i, n, LABEL_R)
        return <text key={a.label} x={x} y={y + 4} textAnchor="middle" fontFamily="Inter" fontSize="13" fill="#DDE4EE">{a.label}</text>
      })}
    </svg>
  )
}
