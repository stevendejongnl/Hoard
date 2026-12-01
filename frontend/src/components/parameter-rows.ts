/** The label and value rows that the panels of the dashboard share. */

import { html, nothing } from 'lit'
import type { TemplateResult } from 'lit'

export const NO_VALUE = '—'

export function renderValue(name: string, value: string, unit = '', extraClass = ''): TemplateResult {
  const unitText = unit === '' ? nothing : html`<span class="value-unit">${unit}</span>`
  return html`<span class="value-field ${extraClass}" data-field=${name}>${value}${unitText}</span>`
}

export function renderField(label: string, name: string, value: string, unit = ''): TemplateResult {
  return html`<div class="parameter-row">
    <span class="parameter-label">${label}</span>${renderValue(name, value, unit)}
  </div>`
}
