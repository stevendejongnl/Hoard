import { buildSpoolName } from './spool-list'
import type { Spool } from './types'

export function describeSpoolName(spool: Spool): string {
  return [buildSpoolName(spool), spool.color].filter(Boolean).join(' ')
}

/** "840 g left", or nothing when the weight is unknown. */
export function describeSpoolRemaining(spool: Spool): string {
  return Number.isFinite(spool.current_weight_g) ? `${Math.round(spool.current_weight_g)} g left` : ''
}

export function describeSpoolChoice(spool: Spool): string {
  const remaining = describeSpoolRemaining(spool)
  return remaining ? `${describeSpoolName(spool)} (${remaining})` : describeSpoolName(spool)
}

/** The base of a material name: "PLA Plus", "PLA+" and "PLA;PLA" are PLA, "PETG-CF" is PETG, "eTPU-95A" is TPU. */
function findMaterialFamily(material: string): string {
  const first =
    material
      .trim()
      .toUpperCase()
      .split(/[\s\-+_;]/)[0] ?? ''
  return first.replace(/^E(?=PLA|PETG|TPU|ABS|ASA)/, '')
}

/** A warning when the file is sliced for another material than the spool holds; empty when either is unknown. */
export function findMaterialMismatch(slicedMaterial: string, spool: Spool | undefined): string {
  const sliced = findMaterialFamily(slicedMaterial)
  if (!spool || !sliced || sliced === findMaterialFamily(spool.material)) return ''
  return `This file is sliced for ${slicedMaterial.split(';')[0]}, the spool is ${spool.material}.`
}
