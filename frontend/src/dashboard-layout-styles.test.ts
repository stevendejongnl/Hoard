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
})
