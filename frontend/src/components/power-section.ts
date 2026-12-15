import { LitElement, html, nothing } from 'lit'
import type { TemplateResult } from 'lit'
import { customElement, property, state } from 'lit/decorators.js'
import {
  cancelAutoPowerOff as cancelAutoPowerOffRequest,
  getAutoPowerOff,
  getEnergy,
  getPowerSequence,
  getSwitches,
  HttpError,
  postponeAutoPowerOff as postponeAutoPowerOffRequest,
  powerOff,
  powerOn,
  setSwitchState,
  shutDownPrinter,
  startPowerSequence,
  stopPowerSequence,
} from '../api'
import { renderIcon } from '../icons'
import {
  describeHeader,
  describeMainButton,
  describeShutdownPlan,
  describeStep,
  offersShutDownAsWell,
} from '../power-ladder'
import type { PowerAction, ShutdownPlan } from '../power-ladder'
import { formatFinishTime } from '../print-job-metrics'
import { findDependentSwitches, findRequiredSwitch, joinLabels } from '../switch-dependencies'
import type { AutoPowerOffStatus, Energy, EnergyFigure, HomeAssistantSwitch, Power } from '../types'
import type { PowerSequence, PrinterState } from '../types'
import '../styles/power.css'
import { askForConfirmation } from './confirmation-dialog'
import { NO_VALUE, renderField } from './parameter-rows'

const SECTION_CHEVRON_SIZE = 14
const ICON_STROKE_WIDTH = 2.4
const REFRESH_MILLISECONDS = 10_000
const READ_AFTER_CHANGE_MILLISECONDS = 2_000
const POLL_MILLISECONDS = 1_000
const SWITCHABLE_STATES = ['on', 'off']
const RUNNING_PHASES = ['starting', 'shutting_down']
const LOCKING_PHASES = [...RUNNING_PHASES, 'printing']
function describeRefusal(error: unknown): string {
  return (error instanceof HttpError && error.detail) || 'That did not work. Try again.'
}

const LOCKED_LABEL = 'Shut down · locked while printing'
const POSTPONE_MINUTES = 60
const SECONDS_PER_MINUTE = 60
const MILLISECONDS_PER_SECOND = 1000

type StopFunction = () => void

function repeatWithInterval(callback: () => void): StopFunction {
  const interval = setInterval(callback, REFRESH_MILLISECONDS)
  return () => clearInterval(interval)
}

function wait(milliseconds: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, milliseconds))
}

function askForShutdown(plan: ShutdownPlan): Promise<boolean> {
  return askForConfirmation('', { title: 'Shut down the printer?', confirmLabel: 'Shut down', ...plan })
}

function formatEnergy(figure: EnergyFigure | null | undefined): string {
  return figure ? `${figure.kwh.toFixed(2)} kWh · €${figure.eur.toFixed(2)}` : NO_VALUE
}

/** The power of the printer: start and shut down in order, every switch, and what it costs. */
@customElement('power-section')
export class PowerSection extends LitElement {
  @property({ attribute: false }) printerState: PrinterState | null = null
  @property({ attribute: false }) power: Power | null = null
  @property({ attribute: false }) now: () => number = () => Date.now()
  @property({ type: String }) timeZone: string | undefined = undefined
  @property({ attribute: false }) switchPower: (turnOn: boolean) => Promise<unknown> = (turnOn) =>
    turnOn ? powerOn() : powerOff()
  @property({ attribute: false }) confirmAction: (message: string) => Promise<boolean> = askForConfirmation
  @property({ attribute: false }) confirmShutdown: (plan: ShutdownPlan) => Promise<boolean> = askForShutdown
  @property({ attribute: false }) loadSwitches: () => Promise<HomeAssistantSwitch[]> = getSwitches
  @property({ attribute: false }) changeSwitch: (key: string, turnOn: boolean) => Promise<unknown> = setSwitchState
  @property({ attribute: false }) loadSequence: () => Promise<PowerSequence> = getPowerSequence
  @property({ attribute: false }) startSequence: () => Promise<PowerSequence> = startPowerSequence
  @property({ attribute: false }) shutDown: () => Promise<PowerSequence> = shutDownPrinter
  @property({ attribute: false }) stopSequence: () => Promise<PowerSequence> = stopPowerSequence
  @property({ attribute: false }) loadEnergy: (since: string) => Promise<Energy> = getEnergy
  @property({ attribute: false }) loadAutoPowerOff: () => Promise<AutoPowerOffStatus> = getAutoPowerOff
  @property({ attribute: false }) postponeAutoPowerOff: (minutes: number) => Promise<unknown> =
    postponeAutoPowerOffRequest
  @property({ attribute: false }) cancelAutoPowerOff: () => Promise<unknown> = cancelAutoPowerOffRequest
  @property({ attribute: false }) repeatEvery: (callback: () => void) => StopFunction = repeatWithInterval
  /** Home Assistant takes a moment before a switched entity reports its new state */
  @property({ attribute: false }) waitBeforeReading: () => Promise<void> = () => wait(READ_AFTER_CHANGE_MILLISECONDS)
  /** the pause between two readings of a sequence that runs */
  @property({ attribute: false }) waitBeforePolling: () => Promise<void> = () => wait(POLL_MILLISECONDS)

  @state() private switches: HomeAssistantSwitch[] = []
  @state() private sequence: PowerSequence | null = null
  @state() private energy: Energy | null = null
  @state() private autoPowerOff: AutoPowerOffStatus | null = null
  @state() private refusal = ''
  private stopRefreshing: StopFunction | null = null
  private isFollowing = false

  createRenderRoot() {
    return this
  }

  connectedCallback(): void {
    super.connectedCallback()
    this.reload()
    this.stopRefreshing = this.repeatEvery(() => this.reload())
  }

  disconnectedCallback(): void {
    super.disconnectedCallback()
    this.stopRefreshing?.()
  }

  protected willUpdate(changed: Map<string, unknown>): void {
    const printerPower = this.power?.switch ?? ''
    if (!changed.has('power') || !SWITCHABLE_STATES.includes(printerPower)) return
    this.switches = this.switches.map((item) => (item.is_printer ? { ...item, state: printerPower } : item))
  }

  private reload(): void {
    void this.reloadSwitches()
    void this.reloadSequence()
    void this.reloadAutoPowerOff()
    void this.reloadEnergy()
  }

  // A failed refresh keeps what is shown: it is not a reason to hide it.
  private async reloadSwitches(): Promise<void> {
    try {
      this.switches = await this.loadSwitches()
    } catch {
      return
    }
  }

  private async reloadSequence(): Promise<void> {
    try {
      this.showSequence(await this.loadSequence())
    } catch {
      return
    }
  }

  private async reloadAutoPowerOff(): Promise<void> {
    try {
      this.autoPowerOff = await this.loadAutoPowerOff()
    } catch {
      return
    }
  }

  private async reloadEnergy(): Promise<void> {
    const midnight = new Date(this.now())
    midnight.setHours(0, 0, 0, 0)
    try {
      this.energy = await this.loadEnergy(midnight.toISOString())
    } catch {
      return
    }
  }

  private showSequence(sequence: PowerSequence): void {
    this.sequence = sequence
    if (RUNNING_PHASES.includes(sequence.phase)) void this.followSequence()
  }

  private isRunning(): boolean {
    return RUNNING_PHASES.includes(this.sequence?.phase ?? '')
  }

  private async followSequence(): Promise<void> {
    if (this.isFollowing) return
    this.isFollowing = true
    while (this.isConnected && this.isRunning()) {
      await this.waitBeforePolling()
      await this.reloadSequence()
      await this.reloadSwitches()
    }
    this.isFollowing = false
  }

  private async commandSequence(command: () => Promise<PowerSequence>): Promise<void> {
    try {
      this.showSequence(await command())
      this.refusal = ''
    } catch (error) {
      this.refusal = describeRefusal(error)
    }
  }

  private async requestShutdown(sequence: PowerSequence): Promise<void> {
    if (!(await this.confirmShutdown(describeShutdownPlan(sequence, this.switches)))) return
    await this.commandSequence(this.shutDown)
  }

  private async runAction(action: PowerAction, sequence: PowerSequence): Promise<void> {
    if (action === 'shut-down') return this.requestShutdown(sequence)
    await this.commandSequence(action === 'start' ? this.startSequence : this.stopSequence)
  }

  private isPrintActive(): boolean {
    return this.printerState?.state === 'printing' || this.printerState?.state === 'paused'
  }

  private confirmSwitchOff(label: string, alsoOff: HomeAssistantSwitch[] = []): Promise<boolean> {
    const warning = this.isPrintActive() ? 'A print is running. ' : ''
    const consequence = alsoOff.length
      ? ` This also switches off ${joinLabels(alsoOff.map((item) => item.label))}.`
      : ''
    return this.confirmAction(`${warning}Switch off ${label}?${consequence}`)
  }

  private async togglePower(turnOn: boolean): Promise<void> {
    if (!turnOn && !(await this.confirmSwitchOff('Printer power'))) return
    try {
      await this.switchPower(turnOn)
    } catch (error) {
      this.refusal = describeRefusal(error)
      return
    }
    this.refusal = ''
    void this.readAfterChange()
  }

  private replaceSwitchStates(keys: string[], state: string): void {
    this.switches = this.switches.map((item) => (keys.includes(item.key) ? { ...item, state } : item))
  }

  private findDependentsThatAreOn(item: HomeAssistantSwitch): HomeAssistantSwitch[] {
    return findDependentSwitches(this.switches, item.key).filter((dependent) => dependent.state === 'on')
  }

  private sendSwitch(item: HomeAssistantSwitch, turnOn: boolean): Promise<unknown> {
    if (item.is_printer) return this.switchPower(turnOn)
    return this.changeSwitch(item.key, turnOn)
  }

  private async readAfterChange(): Promise<void> {
    await this.waitBeforeReading()
    await this.reloadSwitches()
    await this.reloadSequence()
  }

  private async toggleSwitch(item: HomeAssistantSwitch): Promise<void> {
    const turnOn = item.state !== 'on'
    const alsoOff = turnOn ? [] : this.findDependentsThatAreOn(item)
    if (!turnOn && !(await this.confirmSwitchOff(item.label, alsoOff))) return
    try {
      await this.sendSwitch(item, turnOn)
      this.replaceSwitchStates([item.key, ...alsoOff.map((dependent) => dependent.key)], turnOn ? 'on' : 'off')
      void this.readAfterChange()
    } catch {
      return // the switch keeps the state it showed
    }
  }

  /** the needed switch that is not on, which keeps this one off */
  private findMissingSwitch(item: HomeAssistantSwitch): HomeAssistantSwitch | undefined {
    const required = findRequiredSwitch(this.switches, item)
    return required && required.state !== 'on' ? required : undefined
  }

  private renderToggle(label: string, isOn: boolean, isDisabled: boolean, onPress: () => void, key?: string) {
    return html`<button
      class="power-switch ${isOn ? 'on' : ''}"
      role="switch"
      aria-checked=${isOn ? 'true' : 'false'}
      aria-label=${label}
      data-switch=${key ?? nothing}
      ?disabled=${isDisabled}
      @click=${onPress}
    >
      <span class="power-switch-knob"></span>
    </button>`
  }

  private renderSwitchToggle(item: HomeAssistantSwitch, isLocked = false): TemplateResult {
    const missing = this.findMissingSwitch(item)
    const isOn = !missing && item.state === 'on'
    const isDisabled = isLocked || Boolean(missing) || !SWITCHABLE_STATES.includes(item.state)
    return this.renderToggle(item.label, isOn, isDisabled, () => void this.toggleSwitch(item), item.key)
  }

  private renderSwitchLabel(item: HomeAssistantSwitch): TemplateResult {
    return html`<span class="parameter-label" title=${item.description || nothing}>${item.label}</span>`
  }

  private renderSwitchRow(item: HomeAssistantSwitch): TemplateResult {
    const missing = this.findMissingSwitch(item)
    const need = missing ? html`<span class="muted switch-need">needs ${missing.label}</span>` : nothing
    return html`<div class="parameter-row">${this.renderSwitchLabel(item)}${need}${this.renderSwitchToggle(item)}</div>
      ${item.is_printer ? this.renderAutoPowerOff() : nothing}`
  }

  private renderPrinterPowerRow(): TemplateResult {
    const isOn = this.power?.switch === 'on'
    const isDisabled = !SWITCHABLE_STATES.includes(this.power?.switch ?? '')
    return html`<div class="parameter-row">
        <span class="parameter-label">Printer power</span>
        ${this.renderToggle('Printer power', isOn, isDisabled, () => void this.togglePower(!isOn))}
      </div>
      ${this.refusal ? html`<div class="muted power-note">${this.refusal}</div>` : nothing} ${this.renderAutoPowerOff()}`
  }

  /** without a chain of switches: the printer power comes first, unless the list of switches places it */
  private renderSwitchList(): TemplateResult {
    const printerRow = this.switches.some((item) => item.is_printer) ? nothing : this.renderPrinterPowerRow()
    return html`${printerRow} ${this.switches.map((item) => this.renderSwitchRow(item))}`
  }

  /** when the printer goes off by itself, with the buttons to keep it on; nothing when it will not go off */
  private renderAutoPowerOff(): TemplateResult | typeof nothing {
    const offAt = this.autoPowerOff?.off_at
    if (offAt === null || offAt === undefined) return nothing
    const remainingSeconds = Math.max(0, offAt - this.now() / MILLISECONDS_PER_SECOND)
    const minutes = Math.round(remainingSeconds / SECONDS_PER_MINUTE)
    const finish = formatFinishTime(this.now(), remainingSeconds, this.timeZone)
    return html`<div class="auto-power-off" data-field="auto-power-off">
      <span class="muted">Printer off at ${finish} (in ${minutes} min)</span>
      <span class="auto-power-off-buttons">
        <button
          class="button"
          data-action="postpone-auto-power-off"
          @click=${() => this.changeAutoPowerOff(() => this.postponeAutoPowerOff(POSTPONE_MINUTES))}
        >
          Keep on 1 h
        </button>
        <button
          class="button"
          data-action="cancel-auto-power-off"
          @click=${() => this.changeAutoPowerOff(() => this.cancelAutoPowerOff())}
        >
          Cancel
        </button>
      </span>
    </div>`
  }

  private async changeAutoPowerOff(change: () => Promise<unknown>): Promise<void> {
    try {
      await change()
    } finally {
      await this.reloadAutoPowerOff()
    }
  }

  private renderButtons(sequence: PowerSequence): TemplateResult {
    const main = describeMainButton(sequence)
    const alsoShutDown = offersShutDownAsWell(sequence)
      ? html`<button class="button" data-action="power-also-shut-down" @click=${() => this.requestShutdown(sequence)}>
          Shut down
        </button>`
      : nothing
    const label = sequence.phase === 'printing' ? LOCKED_LABEL : main.label
    return html`<div class="power-actions">
        <button
          class="button ${main.isPrimary ? 'primary' : ''}"
          data-action="power-main"
          ?disabled=${main.isDisabled}
          @click=${() => this.runAction(main.action, sequence)}
        >
          ${label}
        </button>
        ${alsoShutDown}
      </div>
      ${this.refusal ? html`<div class="muted power-note">${this.refusal}</div>` : nothing}`
  }

  private isStepLocked(sequence: PowerSequence, index: number): boolean {
    const isAfterFailure = sequence.steps.slice(0, index).some((step) => step.state === 'failed')
    return isAfterFailure || LOCKING_PHASES.includes(sequence.phase)
  }

  private renderStep(sequence: PowerSequence, index: number): TemplateResult {
    const step = sequence.steps[index]
    const words = describeStep(sequence, index)
    const item = this.switches.find((candidate) => candidate.key === step.key)
    return html`<div class="parameter-row power-step tone-${words.tone}">
      <span class="power-step-mark" aria-hidden="true"></span>
      <span class="power-step-text">
        ${item ? this.renderSwitchLabel(item) : html`<span class="parameter-label">${step.label}</span>`}
        <span class="power-step-status">${words.status}</span>
      </span>
      ${item ? this.renderSwitchToggle(item, this.isStepLocked(sequence, index)) : nothing}
    </div>`
  }

  private renderLadder(sequence: PowerSequence): TemplateResult {
    const chain = sequence.steps.map((step) => step.key)
    const others = this.switches.filter((item) => !chain.includes(item.key))
    return html`${this.renderButtons(sequence)}
      <div class="power-ladder">${sequence.steps.map((step, index) => this.renderStep(sequence, index))}</div>
      ${this.renderAutoPowerOff()}
      ${others.length
        ? html`<div class="power-others">${others.map((item) => this.renderSwitchRow(item))}</div>`
        : nothing}`
  }

  private renderEnergy(): TemplateResult {
    const draw = this.power ? String(Math.round(this.power.watts)) : NO_VALUE
    const price = this.power ? this.power.eur_per_kwh.toFixed(2) : NO_VALUE
    const used = this.isPrintActive()
      ? renderField('This print', 'energy-print', formatEnergy(this.energy?.print))
      : renderField('Today', 'energy-today', formatEnergy(this.energy?.today))
    return html`<div class="power-energy">
      ${renderField('Draw now', 'draw', draw, 'W')} ${used} ${renderField('Price', 'price', price, '€/kWh')}
    </div>`
  }

  /** a ladder needs at least a switch before the printer */
  private findLadder(): PowerSequence | null {
    return this.sequence && this.sequence.steps.length > 1 ? this.sequence : null
  }

  render(): TemplateResult {
    const ladder = this.findLadder()
    return html`<div class="section">
      <div class="section-header">
        ${renderIcon('chevron-down', SECTION_CHEVRON_SIZE, ICON_STROKE_WIDTH)}
        <span class="section-title">Power &amp; energy</span>
        <span class="muted power-phase">${ladder ? describeHeader(ladder) : nothing}</span>
      </div>
      <div class="section-body">
        ${ladder ? this.renderLadder(ladder) : this.renderSwitchList()} ${this.renderEnergy()}
      </div>
    </div>`
  }
}

declare global {
  interface HTMLElementTagNameMap {
    'power-section': PowerSection
  }
}
