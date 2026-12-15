import { describe, expect, it } from 'vitest'
import { findDependentSwitches, findRequiredSwitch, joinLabels } from './switch-dependencies'
import type { HomeAssistantSwitch } from './types'

function buildSwitch(key: string, requires: string | null): HomeAssistantSwitch {
  return { key, label: key, entity_id: `switch.${key}`, state: 'on', requires, is_printer: false }
}

describe('findRequiredSwitch', () => {
  it('returns the switch that is required', () => {
    const outlet = buildSwitch('outlet', null)
    const lamp = buildSwitch('lamp', 'outlet')
    expect(findRequiredSwitch([outlet, lamp], lamp)).toBe(outlet)
  })

  it('returns nothing when the switch requires nothing or the list lacks it', () => {
    const lamp = buildSwitch('lamp', 'outlet')
    expect(findRequiredSwitch([lamp], lamp)).toBeUndefined()
    expect(findRequiredSwitch([lamp], buildSwitch('outlet', null))).toBeUndefined()
  })
})

describe('findDependentSwitches', () => {
  it('lists dependents with the deepest first', () => {
    const switches = [buildSwitch('a', null), buildSwitch('b', 'a'), buildSwitch('c', 'b')]
    expect(findDependentSwitches(switches, 'a').map((item) => item.key)).toEqual(['c', 'b'])
  })

  it('stops when switches require each other in a circle', () => {
    const switches = [buildSwitch('a', 'b'), buildSwitch('b', 'a')]
    expect(findDependentSwitches(switches, 'a').map((item) => item.key)).toEqual(['b'])
  })
})

describe('joinLabels', () => {
  it('joins one, two and three labels', () => {
    expect(joinLabels([])).toBe('')
    expect(joinLabels(['A'])).toBe('A')
    expect(joinLabels(['A', 'B'])).toBe('A and B')
    expect(joinLabels(['A', 'B', 'C'])).toBe('A, B and C')
  })
})
