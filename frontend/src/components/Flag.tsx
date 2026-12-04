// Small 22×14 flags. ARG, FRA, BRA and KSA are copied from the design pages; CRO and NED are drawn to match.
export type FlagCode = 'ARG' | 'FRA' | 'CRO' | 'BRA' | 'KSA' | 'NED'

const FLAGS: Record<FlagCode, JSX.Element> = {
  ARG: <><rect width="22" height="14" fill="#75AADB" /><rect y="4.7" width="22" height="4.6" fill="#fff" /><circle cx="11" cy="7" r="1.6" fill="#F6B40E" /></>,
  FRA: <><rect width="7.4" height="14" fill="#002395" /><rect x="7.4" width="7.3" height="14" fill="#fff" /><rect x="14.7" width="7.3" height="14" fill="#ED2939" /></>,
  CRO: <><rect width="22" height="4.7" fill="#C8102E" /><rect y="4.7" width="22" height="4.6" fill="#fff" /><rect y="9.3" width="22" height="4.7" fill="#171796" />
    <rect x="8.5" y="3.5" width="5" height="6" fill="#fff" stroke="#C8102E" strokeWidth=".6" /><rect x="8.5" y="3.5" width="2.5" height="2" fill="#C8102E" /><rect x="11" y="5.5" width="2.5" height="2" fill="#C8102E" /><rect x="8.5" y="7.5" width="2.5" height="2" fill="#C8102E" /></>,
  BRA: <><rect width="22" height="14" fill="#009C3B" /><circle cx="11" cy="7" r="2.6" fill="#002776" /></>,
  KSA: <><rect width="22" height="14" fill="#006C35" /><rect x="5" y="8.5" width="12" height="1.2" fill="#fff" /></>,
  NED: <><rect width="22" height="4.7" fill="#AE1C28" /><rect y="4.7" width="22" height="4.6" fill="#fff" /><rect y="9.3" width="22" height="4.7" fill="#21468B" /></>,
}

export function Flag({ code }: { code: FlagCode }) {
  return (
    <svg className="flag" width="22" height="14" viewBox="0 0 22 14" role="img" aria-label={code}>
      {FLAGS[code]}
    </svg>
  )
}
