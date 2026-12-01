import { LitElement, html, nothing } from 'lit'
import type { TemplateResult } from 'lit'
import { customElement, property } from 'lit/decorators.js'
import {
  cancelPrint as cancelPrintRequest,
  pausePrint as pausePrintRequest,
  resumePrint as resumePrintRequest,
} from '../api'
import { renderIcon } from '../icons'
import {
  calculateRemainingSeconds,
  describeTemperatureStatus,
  formatFilamentMeters,
  formatFinishTime,
  formatSpentDuration,
} from '../print-job-metrics'
import type { PiStats, Power, PrinterState, Temps } from '../types'
import { askForConfirmation } from './confirmation-dialog'
import { NO_VALUE, renderField, renderValue } from './parameter-rows'
import './power-section'

const SECTION_CHEVRON_SIZE = 14
const ICON_STROKE_WIDTH = 2.4
const CANCEL_QUESTION = 'Cancel this print?'

/** The left panel of the dashboard: what the printer is doing right now, as parameters. */
@customElement('printer-parameter-panel')
export class PrinterParameterPanel extends LitElement {
  @property({ attribute: false }) printerState: PrinterState | null = null
  @property({ attribute: false }) temperatures: Temps | null = null
  @property({ attribute: false }) power: Power | null = null
  @property({ attribute: false }) piStats: PiStats | null = null
  /** the slicer's estimate for the whole print, when the file has one */
  @property({ attribute: false }) estimatedSeconds: number | null = null
  @property({ attribute: false }) now: () => number = () => Date.now()
  @property({ type: String }) timeZone: string | undefined = undefined
  /** on a phone the print summary holds pause and cancel, and power comes first; a desktop shows power on the right */
  @property({ type: Boolean }) isPhoneLayout = false
  @property({ attribute: false }) pausePrint: () => Promise<unknown> = pausePrintRequest
  @property({ attribute: false }) resumePrint: () => Promise<unknown> = resumePrintRequest
  @property({ attribute: false }) cancelPrint: () => Promise<unknown> = cancelPrintRequest
  @property({ attribute: false }) confirmAction: (message: string) => Promise<boolean> = askForConfirmation

  createRenderRoot() {
    return this
  }

  private isPrintActive(): boolean {
    return this.printerState?.state === 'printing' || this.printerState?.state === 'paused'
  }

  private renderSectionHeader(title: string): TemplateResult {
    return html`<div class="section-header">
      ${renderIcon('chevron-down', SECTION_CHEVRON_SIZE, ICON_STROKE_WIDTH)}${title}
    </div>`
  }

  private readRemainingSeconds(): number | null {
    const state = this.printerState
    if (!state || !this.isPrintActive()) return null
    return calculateRemainingSeconds({
      estimatedSeconds: this.estimatedSeconds,
      spentSeconds: state.time_remaining,
      progress: state.progress,
    })
  }

  private describeLayer(state: PrinterState): string {
    if (state.layer === null || !state.layer_total) return NO_VALUE
    return `${state.layer} / ${state.layer_total}`
  }

  private renderProgress(state: PrinterState | null): TemplateResult {
    return renderField('Progress', 'progress', state ? state.progress.toFixed(1) : NO_VALUE, state ? '%' : '')
  }

  private renderElapsed(state: PrinterState | null): TemplateResult {
    return renderField('Elapsed', 'elapsed', state ? formatSpentDuration(state.time_remaining) : NO_VALUE)
  }

  private renderRemaining(label: string): TemplateResult {
    const remaining = this.readRemainingSeconds()
    return renderField(label, 'remaining', remaining === null ? NO_VALUE : formatSpentDuration(remaining))
  }

  private renderFinish(label: string): TemplateResult {
    return renderField(label, 'finish', formatFinishTime(this.now(), this.readRemainingSeconds(), this.timeZone))
  }

  private renderSpeed(state: PrinterState | null): TemplateResult {
    return renderField('Speed', 'speed', state ? String(state.speed) : NO_VALUE, state ? 'mm/s' : '')
  }

  private renderFilament(state: PrinterState | null): TemplateResult {
    const meters = state ? formatFilamentMeters(state.filament_used) : NO_VALUE
    return html`<div class="filament-field">${renderField('Filament used', 'filament', meters, state ? 'm' : '')}</div>`
  }

  private renderLayer(state: PrinterState | null): TemplateResult {
    return html`<div class="layer-field">
      ${renderField('Layer', 'layer', state ? this.describeLayer(state) : NO_VALUE)}
    </div>`
  }

  /** two values share a row, so the order is the order of the pairs */
  private renderPairedFields(state: PrinterState | null): TemplateResult {
    return html`${this.renderProgress(state)} ${this.renderLayer(state)} ${this.renderElapsed(state)}
    ${this.renderRemaining('Left')} ${this.renderFinish('Finish')} ${this.renderSpeed(state)}
    ${this.renderFilament(state)}`
  }

  private renderSingleFields(state: PrinterState | null): TemplateResult {
    return html`${this.renderProgress(state)} ${this.renderElapsed(state)} ${this.renderRemaining('Remaining')}
    ${this.renderFinish('Finish at')} ${this.renderSpeed(state)} ${this.renderFilament(state)}
    ${this.renderLayer(state)}`
  }

  private renderFileLine(filename: string): TemplateResult {
    const label = this.isPhoneLayout
      ? html`<div class="parameter-row"><span class="parameter-label">File</span></div>`
      : nothing
    return html`${label}
      <div class="print-file-line monospace" title=${filename}>${filename}</div>`
  }

  private renderPrintJob(): TemplateResult {
    const state = this.isPrintActive() ? this.printerState : null
    return html`<div class="section">
      ${this.renderSectionHeader('Print job')}
      <div class="section-body">
        ${this.renderFileLine(state?.filename ?? NO_VALUE)}
        <div class="print-job-fields">
          ${this.isPhoneLayout ? this.renderSingleFields(state) : this.renderPairedFields(state)}
        </div>
      </div>
    </div>`
  }

  private renderHeater(label: string, color: string, key: 'hotend' | 'bed'): TemplateResult {
    const temperatures = this.temperatures
    const actual = temperatures ? temperatures[`${key}_actual`].toFixed(1) : NO_VALUE
    const target = temperatures ? String(temperatures[`${key}_target`]) : NO_VALUE
    return html`<div class="parameter-row">
      <span class="parameter-label heater-label"
        ><span class="heater-swatch" style="background: ${color}"></span>${label}</span
      >
      <span class="heater-values"
        >${renderValue(`${key}-actual`, actual)}<span class="muted">/</span>${renderValue(`${key}-target`, target)}<span
          class="muted"
          >°C</span
        ></span
      >
    </div>`
  }

  private renderTemperatures(): TemplateResult {
    const status = this.temperatures ? describeTemperatureStatus(this.temperatures) : ''
    return html`<div class="section">
      <div class="section-header">
        ${renderIcon('chevron-down', SECTION_CHEVRON_SIZE, ICON_STROKE_WIDTH)}
        <span class="section-title">Temperatures</span>
        <span class="muted temperature-status">${status}</span>
      </div>
      <div class="section-body">
        ${this.renderHeater('Hotend', '#FFD54F', 'hotend')} ${this.renderHeater('Bed', '#64B5F6', 'bed')}
      </div>
    </div>`
  }

  private renderPower(): TemplateResult {
    return html`<power-section
      .printerState=${this.printerState}
      .power=${this.power}
      .now=${this.now}
      .timeZone=${this.timeZone}
    ></power-section>`
  }

  private renderPi(): TemplateResult {
    const stats = this.piStats
    const percent = (value: number | undefined) => (stats && value !== undefined ? value.toFixed(1) : NO_VALUE)
    return html`<div class="section">
      ${this.renderSectionHeader('Raspberry Pi')}
      <div class="section-body">
        ${renderField('CPU temp', 'cpu-temperature', percent(stats?.cpu_temp), '°C')}
        ${renderField('CPU load', 'cpu-load', percent(stats?.cpu_load), '%')}
        ${renderField('Memory', 'memory', percent(stats?.memory_pct), '%')}
        ${renderField('Disk', 'disk', percent(stats?.disk_pct), '%')}
        ${renderField('Uptime', 'uptime', stats ? formatSpentDuration(stats.uptime_s) : NO_VALUE)}
      </div>
    </div>`
  }

  private async handlePause(): Promise<void> {
    if (this.printerState?.state === 'paused') await this.resumePrint()
    else await this.pausePrint()
  }

  private async handleCancel(): Promise<void> {
    if (!(await this.confirmAction(CANCEL_QUESTION))) return
    await this.cancelPrint()
  }

  private renderButtons(): TemplateResult | typeof nothing {
    if (!this.isPrintActive()) return nothing
    const isPaused = this.printerState?.state === 'paused'
    return html`<div class="parameter-footer">
      <button class="button primary pause-button" @click=${this.handlePause}>
        ${renderIcon(isPaused ? 'play' : 'pause', 16)}${isPaused ? 'Resume print' : 'Pause print'}
      </button>
      <button class="button danger cancel-button" @click=${this.handleCancel}>${renderIcon('close', 16)}Cancel</button>
    </div>`
  }

  private renderPhone(): TemplateResult {
    return html`<div class="parameter-body">
      ${this.renderPower()} ${this.renderPrintJob()} ${this.renderTemperatures()} ${this.renderPi()}
    </div>`
  }

  render(): TemplateResult {
    if (this.isPhoneLayout) return this.renderPhone()
    return html`<div class="parameter-body">
        ${this.renderPrintJob()} ${this.renderTemperatures()} ${this.renderPi()}
      </div>
      ${this.renderButtons()}`
  }
}

declare global {
  interface HTMLElementTagNameMap {
    'printer-parameter-panel': PrinterParameterPanel
  }
}
