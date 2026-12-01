import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

function readStyles(name: string): string {
  const styles = readFileSync(resolve(process.cwd(), `src/styles/${name}.css`), 'utf8')
  return styles.replaceAll(/\/\*[\s\S]*?\*\//g, '')
}

function hasSelector(block: string, selector: string): boolean {
  const selectors = block.split('{').at(-2) ?? ''
  return selectors.split(',').some((candidate) => candidate.trim() === selector)
}

/** the declarations of every rule that names the selector */
function readRules(name: string, selector: string): string {
  const blocks = readStyles(name).split('}')
  return blocks.filter((block) => hasSelector(block, selector)).join('\n')
}

describe('dashboard columns', () => {
  it.each(['.parameter-body', '.list-body', '.dashboard-side', '.dashboard-main'])(
    'lets %s scroll when it does not fit',
    (selector) => {
      expect(readRules('dashboard', selector)).toContain('overflow-y: auto;')
    },
  )

  it('gives the temperature block one height on every screen', () => {
    expect(readRules('dashboard', '.chart-block')).toContain('height: 160px;')
  })

  it('narrows the side columns in a small window', () => {
    expect(readStyles('dashboard')).toContain('grid-template-columns: 260px minmax(0, 1fr) 280px;')
  })

  it('keeps the camera label on one line, clear of the camera buttons', () => {
    const rules = readRules('dashboard', '.camera-overlay')
    expect(rules).toContain('max-width: calc(100% - 90px);')
    expect(rules).toContain('white-space: nowrap;')
  })

  it('keeps the detection strip on one line on a desktop', () => {
    const rules = readRules('dashboard', '.dashboard-main .detection-rule')
    expect(rules).toContain('text-overflow: ellipsis;')
    expect(rules).toContain('white-space: nowrap;')
  })
})

describe('read-only values', () => {
  it('have no box of an input field', () => {
    const rules = readRules('components', '.value-readout')
    expect(rules).toContain('font: 400 12px var(--monospace-family);')
    expect(rules).not.toContain('border')
    expect(rules).not.toContain('background')
  })
})

describe('accented fields of the other pages', () => {
  it('keep their accent colour', () => {
    expect(readRules('components', '.value-field.accented')).toContain('color: var(--accent);')
  })
})

describe('the gram of the cost predictor', () => {
  it('is spaced by its own text only', () => {
    expect(readRules('dashboard', "[data-field='filament-time'] .value-unit")).toContain('margin-left: 0;')
  })
})

describe('the pause and cancel buttons', () => {
  it('keep their label on one line, with less room around it in a narrow window', () => {
    expect(readRules('dashboard', '.parameter-footer .button')).toContain('white-space: nowrap;')
    expect(readRules('dashboard', '.dashboard-layout .parameter-footer .button')).toContain('padding: 0 6px;')
  })
})
