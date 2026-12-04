// The Browse catalogue. Copy, minutes, card art and radar values come from
// design/pages/browse-year.html. Only moments with a scenarioId can be played,
// and only once the backend lists that scenario; the rest are "Coming soon".
import type { FlagCode } from '../components/Flag'
import type { RadarAxis } from '../components/Radar'

export interface Moment {
  key: string
  year: number
  tournament: string
  scenarioId?: string
  title: string
  /** Short line on the card, e.g. "ARG 3–0 CRO · Semi-final · 69'". */
  cardMeta: string
  /** Long line in the detail panel. */
  detailMeta: string
  flag: FlagCode
  minute: string
  art: { run: string; end: [number, number] }
  radar: RadarAxis[]
  difficulty: number // 1 to 5, placeholder
  /** Placeholder moves for moments with no scenario yet. Playable moments use pro_actions. */
  sampleMoves?: string[]
  play?: PlayInfo
}

export type KitId = 'ARG' | 'CRO' | 'FRA'

/** What the Pre-match and Game screens need beyond the scenario JSON. */
export interface PlayInfo {
  pill: string               // "2022 · Semi-final · 69'"
  scoreLine: string          // score when the moment starts, for Pre-match
  flags: [FlagCode, FlagCode]
  shirt: number
  /** Score bug: attack and defence teams, score before the moment, match clock at t = 0 (seconds). */
  attack: KitId
  defend: KitId
  /** Which side of the score bug is the home team (left). */
  home: 'attack' | 'defend'
  scoreBefore: [number, number] // [home, away]
  clockStart: number
  tip: string
}

export const YEARS = [1986, 1998, 2006, 2010, 2014, 2018, 2022] as const
export const DEFAULT_YEAR = 2022

const radar = (touch: number, turn: number, run: number, groundShot: number, volley: number, speed: number): RadarAxis[] => [
  { label: 'Touch', value: touch }, { label: 'Turn', value: turn }, { label: 'Run', value: run },
  { label: 'Ground shot', value: groundShot }, { label: 'Volley', value: volley }, { label: 'Speed', value: speed },
]

export const MOMENTS: Moment[] = [
  {
    key: 'messi_gvardiol', scenarioId: 'messi_gvardiol', year: 2022, tournament: 'FIFA World Cup',
    title: 'Messi beats Gvardiol', cardMeta: "ARG 3–0 CRO · Semi-final · 69'",
    detailMeta: 'Argentina 3–0 Croatia · 13 Dec 2022 · Semi-final', flag: 'ARG', minute: "69'",
    art: { run: 'M20 70 C 60 72, 80 60, 92 66 C 104 72, 112 58, 124 48', end: [124, 48] },
    radar: radar(0.9, 0.8, 0.7, 0.6, 0.08, 0.85), difficulty: 4,
    play: {
      pill: "2022 · Semi-final · 69'", scoreLine: 'Argentina 2–0 Croatia', flags: ['ARG', 'CRO'], shirt: 10,
      attack: 'ARG', defend: 'CRO', home: 'attack', scoreBefore: [2, 0], clockStart: 68 * 60 + 40,
      tip: 'stay light on your feet. The two turns come close together, then hit the cut-back along the ground.',
    },
  },
  {
    key: 'mbappe_volley', scenarioId: 'mbappe_volley', year: 2022, tournament: 'FIFA World Cup',
    title: "Mbappé's volley", cardMeta: "ARG 3–3 FRA · Final · 81'",
    detailMeta: 'Argentina 3–3 France · 18 Dec 2022 · Final', flag: 'FRA', minute: "81'",
    art: { run: 'M70 40 C 90 44, 110 50, 124 46 L 142 48', end: [142, 48] },
    radar: radar(0.2, 0.1, 0.5, 0.1, 0.95, 0.6), difficulty: 3,
    play: {
      pill: "2022 · Final · 81'", scoreLine: 'Argentina 2–1 France', flags: ['ARG', 'FRA'], shirt: 10,
      attack: 'FRA', defend: 'ARG', home: 'defend', scoreBefore: [2, 1], clockStart: 80 * 60 + 25,
      tip: 'watch the ball drop, then swing your whole leg through it. One clean, hard volley.',
    },
  },
  {
    key: 'dimaria_final', year: 2022, tournament: 'FIFA World Cup',
    title: 'Di María finishes the move', cardMeta: "ARG v FRA · Final · 36'",
    detailMeta: 'Argentina v France · 18 Dec 2022 · Final', flag: 'ARG', minute: "36'",
    art: { run: 'M30 30 C 60 50, 90 30, 120 44 L 142 48', end: [142, 48] },
    radar: radar(0.6, 0.2, 0.9, 0.7, 0.1, 0.9), difficulty: 3, sampleMoves: ['Run', 'Touch', 'Ground shot'],
  },
  {
    key: 'richarlison_scissor', year: 2022, tournament: 'FIFA World Cup',
    title: "Richarlison's scissor kick", cardMeta: "BRA 2–0 SRB · Group · 73'",
    detailMeta: 'Brazil 2–0 Serbia · 24 Nov 2022 · Group stage', flag: 'BRA', minute: "73'",
    art: { run: 'M50 66 C 80 60, 110 70, 128 50 L 142 48', end: [142, 48] },
    radar: radar(0.7, 0.5, 0.4, 0.1, 1, 0.5), difficulty: 5, sampleMoves: ['Touch', 'Turn', 'Volley'],
  },
  {
    key: 'messi_molina', year: 2022, tournament: 'FIFA World Cup',
    title: 'Messi threads it to Molina', cardMeta: "NED v ARG · Quarter-final · 35'",
    detailMeta: 'Netherlands v Argentina · 9 Dec 2022 · Quarter-final', flag: 'ARG', minute: "35'",
    art: { run: 'M60 30 C 80 40, 100 56, 124 60 L 142 50', end: [142, 50] },
    radar: radar(0.8, 0.7, 0.5, 0.6, 0.05, 0.4), difficulty: 4, sampleMoves: ['Touch ×2', 'Turn', 'Ground shot'],
  },
  {
    key: 'aldawsari_stunner', year: 2022, tournament: 'FIFA World Cup',
    title: "Al-Dawsari's stunner", cardMeta: "ARG 1–2 KSA · Group · 53'",
    detailMeta: 'Argentina 1–2 Saudi Arabia · 22 Nov 2022 · Group stage', flag: 'KSA', minute: "53'",
    art: { run: 'M80 60 C 100 66, 112 40, 126 40 L 142 46', end: [142, 46] },
    radar: radar(0.7, 0.9, 0.6, 0.9, 0.1, 0.7), difficulty: 4, sampleMoves: ['Touch', 'Turn ×2', 'Ground shot'],
  },
]

export const momentsForYear = (year: number) => MOMENTS.filter(m => m.year === year)

export const momentByScenario = (id: string | undefined) => MOMENTS.find(m => m.scenarioId === id)
export const playableMoments = () => MOMENTS.filter(m => m.scenarioId)
