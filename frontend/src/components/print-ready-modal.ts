import { LitElement, html, nothing } from 'lit'
import type { TemplateResult } from 'lit'
import { customElement, property, state } from 'lit/decorators.js'
import { firmwareRestart, getFileMetadata, getSpools, powerOn, startPrint, updateSpool } from '../api'
import { renderIcon } from '../icons'
import { sseClient } from '../sse'
import { describeSpoolChoice, describeSpoolName, describeSpoolRemaining, findMaterialMismatch } from '../spool-choice'
import type { GcodeFile, Power, Spool } from '../types'
import '../styles/print-ready.css'

type StopFunction = () => void
type Step = 'confirm' | 'needs-power' | 'waiting-power' | 'needs-firmware' | 'waiting-klippy' | 'error'
type Payload = { type: string; data: unknown }

const RETRY_MILLISECONDS = 5000
const SELECT_CHEVRON_SIZE = 12
const ICON_STROKE_WIDTH = 2.4
const SPOOL_HINT = 'The loaded spool is chosen first; the print is booked on it.'

function repeatWithInterval(callback: () => void): StopFunction {
  const interval = setInterval(callback, RETRY_MILLISECONDS)
  return () => clearInterval(interval)
}

/** Asks for a last confirmation before a print starts, and helps to get the printer ready when it is not. */
@customElement('print-ready-modal')
export class PrintReadyModal extends LitElement {
  @property({ attribute: false }) loadSpools: () => Promise<Spool[]> = getSpools
  @property({ attribute: false }) loadMetadata: (filename: string) => Promise<GcodeFile> = getFileMetadata
  @property({ attribute: false }) setLoadedSpool: (identifier: number) => Promise<unknown> = (identifier) =>
    updateSpool(identifier, { active: 1 })
  @property({ attribute: false }) requestStart: (filename: string) => Promise<unknown> = startPrint
  @property({ attribute: false }) requestPowerOn: () => Promise<unknown> = powerOn
  @property({ attribute: false }) requestFirmwareRestart: () => Promise<unknown> = firmwareRestart
  @property({ attribute: false }) subscribeToPayloads: (handler: (payload: Payload) => void) => StopFunction = (
    handler,
  ) => sseClient.subscribe(handler)
  @property({ attribute: false }) repeatEvery: (callback: () => void) => StopFunction = repeatWithInterval

  @state() private isOpen = false
  @state() private filename = ''
  @state() private step: Step = 'confirm'
  @state() private isBusy = false
  @state() private power: Power | null = null
  @state() private spools: Spool[] = []
  @state() private selectedSpoolId: number | null = null
  @state() private slicedMaterial = ''
  @state() private spoolError = ''

  private loadedSpoolId: number | null = null

  private stopListening: StopFunction | null = null
  private stopRetrying: StopFunction | null = null

  createRenderRoot() {
    return this
  }

  connectedCallback(): void {
    super.connectedCallback()
    this.stopListening = this.subscribeToPayloads((payload) => this.receive(payload))
    document.addEventListener('keydown', this.handleKey)
  }

  disconnectedCallback(): void {
    super.disconnectedCallback()
    this.stopListening?.()
    this.stopRetrying?.()
    document.removeEventListener('keydown', this.handleKey)
  }

  private handleKey = (event: KeyboardEvent): void => {
    if (event.key === 'Escape' && this.isOpen) this.close()
  }

  private receive(payload: Payload): void {
    if (payload.type === 'power') this.receivePower(payload.data as Power)
    if (payload.type === 'printer_state' && this.isOpen && this.step === 'waiting-klippy') {
      if ((payload.data as { state: string }).state === 'standby') void this.start()
    }
  }

  private receivePower(power: Power): void {
    this.power = power
    const isWaitingForPower = this.step === 'waiting-power' || this.step === 'needs-power'
    if (isWaitingForPower && power.switch === 'on') this.step = 'needs-firmware'
  }

  /** Opens the confirmation for a file. */
  async tryPrint(filename: string): Promise<void> {
    this.filename = filename
    this.step = 'confirm'
    this.isOpen = true
    this.spools = []
    this.selectedSpoolId = null
    this.loadedSpoolId = null
    this.slicedMaterial = ''
    this.spoolError = ''
    void this.readMaterial(filename)
    this.spools = await this.loadSpools().catch(() => [])
    this.loadedSpoolId = this.spools.find((spool) => spool.active)?.id ?? null
    this.selectedSpoolId = this.loadedSpoolId
  }

  private async readMaterial(filename: string): Promise<void> {
    const metadata = await this.loadMetadata(filename).catch(() => null)
    if (filename === this.filename) this.slicedMaterial = metadata?.filament_type ?? ''
  }

  private chooseSpool(event: Event): void {
    const value = (event.target as HTMLSelectElement).value
    this.selectedSpoolId = value === '' ? null : Number(value)
    this.spoolError = ''
  }

  /** The chosen spool becomes the loaded one before the print starts: the printer books the print on that. */
  private async confirmSpool(): Promise<void> {
    if (this.isBusy) return
    const chosen = this.selectedSpoolId
    if (chosen !== null && chosen !== this.loadedSpoolId) {
      this.isBusy = true
      try {
        await this.setLoadedSpool(chosen)
      } catch {
        this.spoolError = 'Could not save the spool'
        return
      } finally {
        this.isBusy = false
      }
      this.loadedSpoolId = chosen
    }
    await this.start()
  }

  private close(): void {
    this.stopRetrying?.()
    this.stopRetrying = null
    this.isOpen = false
    this.isBusy = false
    this.step = 'confirm'
  }

  private async start(): Promise<void> {
    if (this.isBusy) return
    this.isBusy = true
    try {
      await this.requestStart(this.filename)
      this.close()
      this.dispatchEvent(new CustomEvent('print-started', { bubbles: true, composed: true }))
    } catch {
      this.isBusy = false
      if (this.step === 'confirm') this.step = this.power?.switch === 'on' ? 'needs-firmware' : 'needs-power'
    }
  }

  private async switchPowerOn(): Promise<void> {
    this.isBusy = true
    try {
      await this.requestPowerOn()
      this.step = 'waiting-power'
    } catch {
      this.step = 'error'
    }
    this.isBusy = false
  }

  private async restartFirmware(): Promise<void> {
    this.isBusy = true
    try {
      await this.requestFirmwareRestart()
      this.step = 'waiting-klippy'
      this.stopRetrying = this.repeatEvery(() => void this.start())
    } catch {
      this.step = 'error'
    }
    this.isBusy = false
  }

  private renderCheck(name: string, text: string): TemplateResult {
    return html`<div class="ready-check" data-check=${name}>
      <span class="ready-check-mark">${renderIcon('play', 12)}</span>${text}
    </div>`
  }

  private renderSpoolOption(spool: Spool): TemplateResult {
    return html`<option value=${spool.id} ?selected=${spool.id === this.selectedSpoolId}>
      ${describeSpoolChoice(spool)}
    </option>`
  }

  private renderSpoolDot(spool: Spool | undefined): TemplateResult | typeof nothing {
    if (!spool) return nothing
    return html`<span class="spool-dot" style="background: ${spool.color_hex ?? 'transparent'}"></span>`
  }

  private renderSpoolRemaining(spool: Spool | undefined): TemplateResult | typeof nothing {
    const remaining = spool ? describeSpoolRemaining(spool) : ''
    return remaining ? html`<span class="ready-spool-remaining">${remaining}</span>` : nothing
  }

  /** The drawn field: the native select lies invisibly on top of it, so keyboard and screen readers use the select. */
  private renderSpoolField(selected: Spool | undefined): TemplateResult {
    const name = selected ? describeSpoolName(selected) : 'No spool loaded'
    return html`<span class="ready-spool-field" aria-hidden="true">
      <span class="ready-spool-choice"
        >${this.renderSpoolDot(selected)}<span class="ready-spool-name">${name}</span></span
      >
      <span class="ready-spool-choice"
        >${this.renderSpoolRemaining(selected)}${renderIcon(
          'chevron-down',
          SELECT_CHEVRON_SIZE,
          ICON_STROKE_WIDTH,
        )}</span
      >
    </span>`
  }

  private renderSpool(): TemplateResult {
    const selected = this.spools.find((spool) => spool.id === this.selectedSpoolId)
    const warning = findMaterialMismatch(this.slicedMaterial, selected)
    return html`<label class="ready-spool" data-check="spool">
        <span class="muted ready-label">Spool</span>
        <span class="ready-spool-select">
          ${this.renderSpoolField(selected)}
          <select aria-label="Spool" @change=${this.chooseSpool}>
            ${this.loadedSpoolId === null
              ? html`<option value="" ?selected=${this.selectedSpoolId === null}>No spool loaded</option>`
              : nothing}
            ${this.spools.map((spool) => this.renderSpoolOption(spool))}
          </select>
        </span>
        <span class="muted ready-spool-hint">${SPOOL_HINT}</span>
      </label>
      ${warning ? html`<div class="ready-warning" role="alert">${warning}</div>` : nothing}
      ${this.spoolError ? html`<div class="ready-spool-error" role="alert">${this.spoolError}</div>` : nothing}`
  }

  private renderConfirm(): TemplateResult {
    return html`<div class="ready-body">
        <div class="muted ready-label">File</div>
        <div class="monospace ready-file">${this.filename}</div>
        ${this.renderSpool()} ${this.renderCheck('bed', 'Bed is clear')}
      </div>
      <div class="ready-footer">
        <button class="button cancel-button" @click=${this.close}>Cancel</button>
        <button class="button primary start-button" ?disabled=${this.isBusy} @click=${this.confirmSpool}>
          Start print
        </button>
      </div>`
  }

  private renderStepContent(text: string, button: TemplateResult | typeof nothing): TemplateResult {
    return html`<div class="ready-body"><div class="ready-step">${text}</div></div>
      <div class="ready-footer">
        <button class="button cancel-button" @click=${this.close}>Cancel</button>${button}
      </div>`
  }

  private renderStep(): TemplateResult {
    const disabled = this.isBusy
    if (this.step === 'needs-power') {
      return this.renderStepContent(
        'Printer power is off.',
        html`<button class="button primary power-on-button" ?disabled=${disabled} @click=${this.switchPowerOn}>
          Turn on power
        </button>`,
      )
    }
    if (this.step === 'waiting-power') return this.renderStepContent('Waiting for the printer to start…', nothing)
    if (this.step === 'needs-firmware') {
      return this.renderStepContent(
        'Klipper is not connected.',
        html`<button class="button primary restart-button" ?disabled=${disabled} @click=${this.restartFirmware}>
          Restart firmware
        </button>`,
      )
    }
    if (this.step === 'waiting-klippy') return this.renderStepContent('Waiting for Klipper to become ready…', nothing)
    return this.renderStepContent('Could not reach the printer.', nothing)
  }

  render(): TemplateResult | typeof nothing {
    if (!this.isOpen) return nothing
    return html`<div class="ready-overlay" @click=${this.close}>
      <div
        class="ready-dialog"
        role="dialog"
        aria-label="Start print"
        @click=${(event: Event) => event.stopPropagation()}
      >
        <div class="section-header ready-title">Start print</div>
        ${this.step === 'confirm' ? this.renderConfirm() : this.renderStep()}
      </div>
    </div>`
  }
}

declare global {
  interface HTMLElementTagNameMap {
    'print-ready-modal': PrintReadyModal
  }
}
