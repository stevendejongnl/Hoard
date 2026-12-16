import { describe, expect, it } from 'vitest'
import { describeSpoolChoice, describeSpoolName, describeSpoolRemaining, findMaterialMismatch } from './spool-choice'
import type { Spool } from './types'

function buildSpool(overrides: Partial<Spool> = {}): Spool {
  return {
    id: 1,
    brand: 'Prusament',
    material: 'PLA',
    color: 'Red',
    color_hex: null,
    cost_per_gram: 0.02,
    initial_weight_g: 1000,
    current_weight_g: 640.4,
    notes: null,
    active: 1,
    created_at: 0,
    ...overrides,
  }
}

describe('describeSpoolChoice', () => {
  it('names the spool with its colour and rounded weight', () => {
    expect(describeSpoolChoice(buildSpool())).toBe('Prusament PLA Red (640 g left)')
  })

  it('leaves the weight out when it is not a number', () => {
    expect(describeSpoolChoice(buildSpool({ current_weight_g: Number.NaN, color: '' }))).toBe('Prusament PLA')
  })
})

describe('findMaterialMismatch', () => {
  it('accepts materials of the same family', () => {
    expect(findMaterialMismatch('PLA Plus', buildSpool())).toBe('')
    expect(findMaterialMismatch('PLA;PLA', buildSpool({ material: 'PLA+' }))).toBe('')
    expect(findMaterialMismatch('PETG-CF', buildSpool({ material: 'PETG' }))).toBe('')
    expect(findMaterialMismatch('eTPU-95A', buildSpool({ material: 'TPU' }))).toBe('')
  })

  it('warns when the families differ', () => {
    expect(findMaterialMismatch('PETG;PETG', buildSpool())).toBe('This file is sliced for PETG, the spool is PLA.')
  })

  it('stays silent when the spool or the material is unknown', () => {
    expect(findMaterialMismatch('PLA', undefined)).toBe('')
    expect(findMaterialMismatch('', buildSpool())).toBe('')
  })
})

describe('describeSpoolName', () => {
  it('names the brand, the material and the color', () => {
    expect(describeSpoolName(buildSpool())).toBe('Prusament PLA Red')
  })
})

describe('describeSpoolRemaining', () => {
  it('gives the rounded grams left', () => {
    expect(describeSpoolRemaining(buildSpool({ current_weight_g: 640.4 }))).toBe('640 g left')
  })

  it('is empty when the weight is unknown', () => {
    expect(describeSpoolRemaining(buildSpool({ current_weight_g: Number.NaN }))).toBe('')
  })
})
