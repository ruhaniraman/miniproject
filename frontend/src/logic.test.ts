import { describe, expect, it } from 'vitest'
import { moveChips, moveInGrid, stepYear } from './logic'

describe('moveChips', () => {
  it('counts the Messi moment from its pro_actions', () => {
    expect(moveChips([
      { t: 8.7, action: 'turn', foot: 'L' },
      { t: 1.5, action: 'touch', foot: 'L' },
      { t: 10.1, action: 'turn', foot: 'L' },
      { t: 12.89, action: 'ground_shot', foot: 'R' },
    ])).toEqual(['Touch', 'Turn ×2', 'Ground shot'])
  })
  it('handles a single volley and an empty list', () => {
    expect(moveChips([{ t: 6.43, action: 'volley', foot: 'R' }])).toEqual(['Volley'])
    expect(moveChips([])).toEqual([])
  })
})

describe('stepYear', () => {
  const years = [1986, 1998, 2022]
  it('steps and stops at the ends', () => {
    expect(stepYear(years, 1998, 1)).toBe(2022)
    expect(stepYear(years, 2022, 1)).toBe(2022)
    expect(stepYear(years, 1986, -1)).toBe(1986)
  })
  it('falls back to the latest year for an unknown one', () => {
    expect(stepYear(years, 1950, 1)).toBe(2022)
  })
})

describe('moveInGrid', () => {
  it('moves in a 2-wide grid of 6 and stays inside it', () => {
    expect(moveInGrid(0, 6, 2, 'ArrowRight')).toBe(1)
    expect(moveInGrid(1, 6, 2, 'ArrowRight')).toBe(1)
    expect(moveInGrid(1, 6, 2, 'ArrowDown')).toBe(3)
    expect(moveInGrid(4, 6, 2, 'ArrowDown')).toBe(4)
    expect(moveInGrid(0, 6, 2, 'ArrowUp')).toBe(0)
    expect(moveInGrid(2, 3, 2, 'ArrowRight')).toBe(2)
  })
})
