import { afterEach, describe, expect, it } from 'vitest'
import type { ShutdownPlan } from '../power-ladder'
import type { AutoPowerOffStatus, Energy, HomeAssistantSwitch, Power, PowerSequence, PrinterState } from '../types'
import { HttpError } from '../api'
import './power-section'
import type { PowerSection } from './power-section'

const printingState: PrinterState = {
  state: 'printing',
  filename: 'Piedistallo+per+lego+F1+2Posti.gcode',
  progress: 1.8,
  layer: null,
  layer_total: null,
  time_remaining: 415,
  filament_used: 660,
  speed: 30,
  z_position: 0.6,
}
const power: Power = { watts: 109, eur_per_kwh: 0.16, switch: 'on' }

interface Calls {
  powerSwitches: boolean[]
  confirmations: string[]
}

const createCalls = (): Calls => ({ powerSwitches: [], confirmations: [] })

const unreadable = async (): Promise<never> => {
  throw new Error('offline')
}

async function createPanel(
  calls: Calls,
  properties: Partial<PowerSection> = {},
  isConfirmed = true,
): Promise<PowerSection> {
  const panel = document.createElement('power-section') as PowerSection
  panel.printerState = printingState
  panel.power = power
  panel.now = () => new Date('2026-10-27T14:56:00Z').getTime()
  panel.timeZone = 'UTC'
  panel.loadSwitches = async () => []
  panel.loadSequence = unreadable
  panel.loadAutoPowerOff = unreadable
  panel.loadEnergy = unreadable
  panel.switchPower = async (turnOn) => void calls.powerSwitches.push(turnOn)
  panel.confirmAction = async (message) => {
    calls.confirmations.push(message)
    return isConfirmed
  }
  panel.repeatEvery = () => () => undefined
  Object.assign(panel, properties)
  document.body.appendChild(panel)
  await panel.updateComplete
  return panel
}

function readField(panel: PowerSection, name: string): string {
  return panel.querySelector(`[data-field="${name}"]`)?.textContent?.trim() ?? ''
}

async function press(panel: PowerSection, selector: string): Promise<void> {
  panel.querySelector<HTMLElement>(selector)?.click()
  await panel.updateComplete
}

afterEach(() => {
  document.body.replaceChildren()
})

describe('energy', () => {
  it('shows the draw and the price of power', async () => {
    const panel = await createPanel(createCalls())
    expect(readField(panel, 'draw')).toBe('109W')
    expect(readField(panel, 'price')).toBe('0.16€/kWh')
  })

  it('shows the power switch as on and switches it off when pressed', async () => {
    const callLog = createCalls()
    const panel = await createPanel(callLog)
    const toggle = panel.querySelector('button.power-switch')
    expect(toggle?.getAttribute('aria-checked')).toBe('true')
    await press(panel, 'button.power-switch')
    expect(callLog.powerSwitches).toEqual([false])
  })

  const settle = () => new Promise((resolve) => setTimeout(resolve, 0))
  const figures: Energy = { today: { kwh: 0.42, eur: 0.07 }, print: { kwh: 0.31, eur: 0.05 } }

  it('shows the energy of today, asked from the start of the day', async () => {
    const asked: string[] = []
    const panel = await createPanel(createCalls(), {
      printerState: { ...printingState, state: 'standby' },
      loadEnergy: async (since) => {
        asked.push(since)
        return { ...figures, print: null }
      },
    })
    await settle()
    expect(readField(panel, 'energy-today')).toBe('0.42 kWh · €0.07')
    const midnight = new Date(panel.now())
    midnight.setHours(0, 0, 0, 0)
    expect(asked).toEqual([midnight.toISOString()])
  })

  it('shows the energy of the print in place of today during a print', async () => {
    const panel = await createPanel(createCalls(), { loadEnergy: async () => figures })
    await settle()
    expect(readField(panel, 'energy-print')).toBe('0.31 kWh · €0.05')
    expect(panel.querySelector('[data-field="energy-today"]')).toBeNull()
  })

  it('shows no figure without statistics', async () => {
    const panel = await createPanel(createCalls())
    expect(readField(panel, 'energy-print')).toBe('—')
  })
})

describe('the ladder', () => {
  const settle = async (panel: PowerSection) => {
    await new Promise((resolve) => setTimeout(resolve, 0))
    await panel.updateComplete
  }
  const step = (key: string, label: string, state: 'off' | 'ready' | 'waiting', wait = '') => ({
    key,
    label,
    wait,
    shuts_down_host: wait === 'moonraker',
    switch: state === 'off' ? 'off' : 'on',
    state,
  })
  const offSteps = [
    step('power-strip', 'Power strip', 'ready'),
    step('raspberry-pi', 'Raspberry Pi', 'off', 'moonraker'),
    step('printer', 'Printer', 'off', 'klipper'),
  ]
  const readySteps = [
    step('power-strip', 'Power strip', 'ready'),
    step('raspberry-pi', 'Raspberry Pi', 'ready', 'moonraker'),
    step('printer', 'Printer', 'ready', 'klipper'),
  ]
  const sequence = (phase: PowerSequence['phase'], steps = offSteps): PowerSequence => ({
    phase,
    steps,
    elapsed_seconds: phase === 'starting' ? 24 : null,
    started_in_seconds: null,
    error: '',
    failed_run: null,
  })
  const switches: HomeAssistantSwitch[] = [
    ['power-strip', 'Power strip', null],
    ['raspberry-pi', 'Raspberry Pi', 'power-strip'],
    ['printer', 'Printer', 'raspberry-pi'],
    ['filament-dryer', 'Filament dryer', 'power-strip'],
  ].map(([key, label, requires]) => ({
    key: key!,
    label: label!,
    entity_id: `switch.${key}`,
    state: key === 'filament-dryer' ? 'on' : 'off',
    requires,
    is_printer: key === 'printer',
    description: '',
  }))

  async function createLadder(value: PowerSequence, properties: Partial<PowerSection> = {}): Promise<PowerSection> {
    const panel = await createPanel(createCalls(), {
      printerState: { ...printingState, state: 'standby' },
      power: { ...power, switch: 'off' },
      loadSwitches: async () => switches,
      loadSequence: async () => value,
      waitBeforePolling: () => new Promise(() => undefined),
      ...properties,
    })
    await settle(panel)
    return panel
  }

  const mainButton = (panel: PowerSection) => panel.querySelector<HTMLButtonElement>('[data-action="power-main"]')!
  const stepLabels = (panel: PowerSection) =>
    [...panel.querySelectorAll('.power-step .parameter-label')].map((label) => label.textContent)

  it('shows the chain as steps with their words, and the other switches below', async () => {
    const panel = await createLadder(sequence('standby'))
    expect(stepLabels(panel)).toEqual(['Power strip', 'Raspberry Pi', 'Printer'])
    expect([...panel.querySelectorAll('.power-step-status')].map((item) => item.textContent)).toEqual([
      'on',
      'off',
      'needs Raspberry Pi',
    ])
    expect(panel.querySelector('.power-others button[data-switch="filament-dryer"]')).not.toBeNull()
    expect(panel.querySelector('.power-phase')?.textContent).toBe('Standby')
  })

  it('starts the printer with one button', async () => {
    let started = 0
    const panel = await createLadder(sequence('standby'), {
      startSequence: async () => {
        started += 1
        return sequence('starting')
      },
    })
    expect(mainButton(panel).textContent?.trim()).toBe('Start printer')
    mainButton(panel).click()
    await settle(panel)
    expect(started).toBe(1)
    expect(mainButton(panel).textContent?.trim()).toBe('Stop starting')
    expect(panel.querySelector('.power-phase')?.textContent).toBe('Starting · 0:24')
  })

  it('follows a running sequence until it is done', async () => {
    const answers = [sequence('starting'), sequence('ready', readySteps)]
    const panel = await createLadder(sequence('starting'), {
      loadSequence: async () => (answers.length > 1 ? answers.shift()! : answers[0]),
      waitBeforePolling: async () => undefined,
    })
    await settle(panel)
    expect(mainButton(panel).textContent?.trim()).toBe('Shut down')
  })

  it('locks the switches of the chain while a sequence runs', async () => {
    const panel = await createLadder(sequence('starting'))
    const toggles = [...panel.querySelectorAll<HTMLButtonElement>('.power-step button.power-switch')]
    expect(toggles.map((toggle) => toggle.disabled)).toEqual([true, true, true])
  })

  it('asks before it shuts down, with the plan', async () => {
    const plans: ShutdownPlan[] = []
    let shutDowns = 0
    const panel = await createLadder(sequence('ready', readySteps), {
      confirmShutdown: async (plan) => {
        plans.push(plan)
        return true
      },
      shutDown: async () => {
        shutDowns += 1
        return sequence('shutting_down', readySteps)
      },
    })
    mainButton(panel).click()
    await settle(panel)
    expect(plans[0].steps[0]).toBe('Switch the printer off')
    expect(plans[0].note).toBe('Filament dryer is on. It goes off with Power strip.')
    expect(shutDowns).toBe(1)
    expect(mainButton(panel).textContent?.trim()).toBe('Keep on')
  })

  it('leaves everything on when the shutdown is not confirmed', async () => {
    let shutDowns = 0
    const panel = await createLadder(sequence('ready', readySteps), {
      confirmShutdown: async () => false,
      shutDown: async () => {
        shutDowns += 1
        return sequence('shutting_down')
      },
    })
    mainButton(panel).click()
    await settle(panel)
    expect(shutDowns).toBe(0)
  })

  it('locks the shut down button during a print and says why', async () => {
    const panel = await createLadder(sequence('printing', readySteps))
    expect(mainButton(panel).disabled).toBe(true)
    expect(panel.querySelector('[data-action="power-main"]')?.textContent?.trim()).toBe(
      'Shut down · locked while printing',
    )
    expect(panel.querySelector('.power-note')).toBeNull()
  })

  it('offers to shut down as well when a computer is on and the printer is not', async () => {
    const steps = [readySteps[0], readySteps[1], offSteps[2]]
    const panel = await createLadder(sequence('standby', steps))
    expect(panel.querySelector('[data-action="power-also-shut-down"]')?.textContent?.trim()).toBe('Shut down')
  })

  it('says why a command was refused', async () => {
    const panel = await createLadder(sequence('standby'), {
      startSequence: async () => {
        throw new HttpError(409, 'Conflict', 'Stop the sequence that is running first')
      },
    })
    mainButton(panel).click()
    await settle(panel)
    expect(panel.querySelector('.power-note')?.textContent).toBe('Stop the sequence that is running first')
  })
})

describe('extra switches', () => {
  const powerStrip: HomeAssistantSwitch = {
    key: 'power-strip',
    label: 'Power strip',
    entity_id: 'switch.feed_plug',
    state: 'on',
    requires: null,
    is_printer: false,
  }
  const raspberryPi: HomeAssistantSwitch = {
    key: 'raspberry-pi',
    label: 'Raspberry Pi',
    entity_id: 'switch.pi_outlet',
    state: 'off',
    requires: null,
    is_printer: false,
  }
  const switches: HomeAssistantSwitch[] = [powerStrip, raspberryPi]

  interface SwitchChange {
    key: string
    turnOn: boolean
  }

  async function createPanelWithSwitches(
    calls: Calls,
    options: {
      switches?: HomeAssistantSwitch[]
      isConfirmed?: boolean
      properties?: Partial<PowerSection>
    } = {},
  ): Promise<{ panel: PowerSection; changes: SwitchChange[] }> {
    const changes: SwitchChange[] = []
    const panel = await createPanel(
      calls,
      {
        loadSwitches: async () => options.switches ?? switches,
        changeSwitch: async (key, turnOn) => void changes.push({ key, turnOn }),
        ...options.properties,
      },
      options.isConfirmed ?? true,
    )
    await settle(panel)
    return { panel, changes }
  }

  async function settle(panel: PowerSection): Promise<void> {
    await new Promise((resolve) => setTimeout(resolve, 0))
    await panel.updateComplete
  }

  function findSwitch(panel: PowerSection, key: string): HTMLButtonElement {
    return panel.querySelector<HTMLButtonElement>(`button[data-switch="${key}"]`)!
  }

  it('shows a toggle for every configured switch, with its label and state', async () => {
    const { panel } = await createPanelWithSwitches(createCalls())
    expect(panel.querySelectorAll('button[data-switch]')).toHaveLength(2)
    expect(findSwitch(panel, 'power-strip').getAttribute('aria-label')).toBe('Power strip')
    expect(findSwitch(panel, 'power-strip').getAttribute('aria-checked')).toBe('true')
    expect(findSwitch(panel, 'raspberry-pi').getAttribute('aria-checked')).toBe('false')
  })

  it('shows no extra rows when no switch is configured', async () => {
    const { panel } = await createPanelWithSwitches(createCalls(), { switches: [] })
    expect(panel.querySelectorAll('button[data-switch]')).toHaveLength(0)
  })

  it('shows no extra rows when the switches cannot be loaded', async () => {
    const panel = await createPanel(createCalls(), {
      loadSwitches: async () => {
        throw new Error('offline')
      },
    })
    await settle(panel)
    expect(panel.querySelectorAll('button[data-switch]')).toHaveLength(0)
  })

  it('turns a switch on without asking', async () => {
    const calls = createCalls()
    const { panel, changes } = await createPanelWithSwitches(calls)
    findSwitch(panel, 'raspberry-pi').click()
    await settle(panel)
    expect(calls.confirmations).toEqual([])
    expect(changes).toEqual([{ key: 'raspberry-pi', turnOn: true }])
    expect(findSwitch(panel, 'raspberry-pi').getAttribute('aria-checked')).toBe('true')
  })

  it('asks before it turns a switch off', async () => {
    const calls = createCalls()
    const { panel, changes } = await createPanelWithSwitches(calls, {
      properties: { printerState: { ...printingState, state: 'standby' } },
    })
    findSwitch(panel, 'power-strip').click()
    await settle(panel)
    expect(calls.confirmations).toEqual(['Switch off Power strip?'])
    expect(changes).toEqual([{ key: 'power-strip', turnOn: false }])
    expect(findSwitch(panel, 'power-strip').getAttribute('aria-checked')).toBe('false')
  })

  it('warns that a print is running when a switch is turned off during one', async () => {
    const calls = createCalls()
    const { panel } = await createPanelWithSwitches(calls)
    findSwitch(panel, 'power-strip').click()
    await settle(panel)
    expect(calls.confirmations).toEqual(['A print is running. Switch off Power strip?'])
  })

  it('leaves the switch on when the question is not confirmed', async () => {
    const { panel, changes } = await createPanelWithSwitches(createCalls(), { isConfirmed: false })
    findSwitch(panel, 'power-strip').click()
    await settle(panel)
    expect(changes).toEqual([])
    expect(findSwitch(panel, 'power-strip').getAttribute('aria-checked')).toBe('true')
  })

  it('keeps the state it showed when changing the switch fails', async () => {
    const { panel } = await createPanelWithSwitches(createCalls(), {
      properties: {
        changeSwitch: async () => {
          throw new Error('offline')
        },
      },
    })
    findSwitch(panel, 'raspberry-pi').click()
    await settle(panel)
    expect(findSwitch(panel, 'raspberry-pi').getAttribute('aria-checked')).toBe('false')
  })

  it('disables a switch that Home Assistant cannot reach', async () => {
    const { panel } = await createPanelWithSwitches(createCalls(), {
      switches: [{ ...raspberryPi, state: 'unavailable' }],
    })
    expect(findSwitch(panel, 'raspberry-pi').disabled).toBe(true)
  })

  it('reads the states again every ten seconds on its own', async () => {
    let loads = 0
    let refresh: () => void = () => undefined
    await createPanelWithSwitches(createCalls(), {
      properties: {
        repeatEvery: (callback) => {
          refresh = callback
          return () => undefined
        },
        loadSwitches: async () => {
          loads += 1
          return switches
        },
      },
    })
    expect(loads).toBe(1)
    refresh()
    await new Promise((resolve) => setTimeout(resolve, 0))
    expect(loads).toBe(2)
  })

  it('reads the states again after a switch changed', async () => {
    let loads = 0
    const { panel } = await createPanelWithSwitches(createCalls(), {
      properties: {
        waitBeforeReading: async () => undefined,
        loadSwitches: async () => {
          loads += 1
          return switches
        },
      },
    })
    findSwitch(panel, 'raspberry-pi').click()
    await settle(panel)
    await settle(panel)
    expect(loads).toBe(2)
  })
})

describe('switch order and needs', () => {
  function createSwitch(key: string, label: string, state: string, requires: string | null = null) {
    return { key, label, entity_id: `switch.${key}`, state, requires, is_printer: key === 'printer' }
  }

  const strip = createSwitch('power-strip', 'Power strip', 'on')
  const pi = createSwitch('raspberry-pi', 'Raspberry Pi', 'on', 'power-strip')
  const printer = createSwitch('printer', 'Printer', 'on', 'raspberry-pi')
  const dryer = createSwitch('filament-dryer', 'Filament dryer', 'off', 'power-strip')

  async function createPanelWith(
    calls: Calls,
    switches: HomeAssistantSwitch[],
    properties: Partial<PowerSection> = {},
  ): Promise<{ panel: PowerSection; changes: string[] }> {
    const changes: string[] = []
    const panel = await createPanel(calls, {
      printerState: { ...printingState, state: 'standby' },
      loadSwitches: async () => switches,
      changeSwitch: async (key, turnOn) => void changes.push(`${key} ${turnOn ? 'on' : 'off'}`),
      waitBeforeReading: () => new Promise(() => undefined),
      ...properties,
    })
    await new Promise((resolve) => setTimeout(resolve, 0))
    await panel.updateComplete
    return { panel, changes }
  }

  function readLabels(panel: PowerSection): (string | null)[] {
    return [...panel.querySelectorAll('button.power-switch')].map((button) => button.getAttribute('aria-label'))
  }

  function findRow(panel: PowerSection, label: string): HTMLElement {
    return panel.querySelector<HTMLElement>(`button.power-switch[aria-label="${label}"]`)!.closest('.parameter-row')!
  }

  function findButton(panel: PowerSection, label: string): HTMLButtonElement {
    return panel.querySelector<HTMLButtonElement>(`button.power-switch[aria-label="${label}"]`)!
  }

  it('shows the switches in the configured order, the printer power among them', async () => {
    const { panel } = await createPanelWith(createCalls(), [strip, pi, printer, dryer])
    expect(readLabels(panel)).toEqual(['Power strip', 'Raspberry Pi', 'Printer', 'Filament dryer'])
  })

  it('puts the printer power first when the list does not hold it', async () => {
    const { panel } = await createPanelWith(createCalls(), [strip, pi])
    expect(readLabels(panel)).toEqual(['Printer power', 'Power strip', 'Raspberry Pi'])
  })

  it('locks a switch whose needed switch is off, says what it needs and shows it off', async () => {
    const { panel } = await createPanelWith(createCalls(), [
      { ...strip, state: 'off' },
      { ...pi, state: 'unavailable' },
    ])
    expect(findButton(panel, 'Raspberry Pi').disabled).toBe(true)
    expect(findButton(panel, 'Raspberry Pi').getAttribute('aria-checked')).toBe('false')
    expect(findRow(panel, 'Raspberry Pi').querySelector('.switch-need')?.textContent).toBe('needs Power strip')
    expect(findRow(panel, 'Power strip').querySelector('.switch-need')).toBeNull()
  })

  it('locks the printer power while the Pi is off', async () => {
    const { panel } = await createPanelWith(createCalls(), [strip, { ...pi, state: 'off' }, printer], {
      power: { ...power, switch: 'off' },
    })
    expect(findButton(panel, 'Printer').disabled).toBe(true)
    expect(findRow(panel, 'Printer').querySelector('.switch-need')?.textContent).toBe('needs Raspberry Pi')
  })

  it('shows the printer power as the next power event tells and switches it through the power', async () => {
    const calls = createCalls()
    const { panel, changes } = await createPanelWith(calls, [strip, pi, { ...printer, state: 'off' }])
    expect(findButton(panel, 'Printer').getAttribute('aria-checked')).toBe('false')
    panel.power = { ...power, switch: 'on' }
    await panel.updateComplete
    expect(findButton(panel, 'Printer').getAttribute('aria-checked')).toBe('true')
    findButton(panel, 'Printer').click()
    await new Promise((resolve) => setTimeout(resolve, 0))
    expect(calls.confirmations).toEqual(['Switch off Printer?'])
    expect(calls.powerSwitches).toEqual([false])
    expect(changes).toEqual([])
  })

  it('names what goes off with a switch, and shows those off after', async () => {
    const calls = createCalls()
    const { panel, changes } = await createPanelWith(calls, [strip, pi, printer, dryer])
    findButton(panel, 'Power strip').click()
    await new Promise((resolve) => setTimeout(resolve, 0))
    await panel.updateComplete
    expect(calls.confirmations).toEqual(['Switch off Power strip? This also switches off Printer and Raspberry Pi.'])
    expect(changes).toEqual(['power-strip off'])
    expect(readLabels(panel).map((label) => findButton(panel, label!).getAttribute('aria-checked'))).toEqual([
      'false',
      'false',
      'false',
      'false',
    ])
  })

  it('lists three or more with commas', async () => {
    const calls = createCalls()
    const { panel } = await createPanelWith(calls, [strip, pi, printer, { ...dryer, state: 'on' }])
    findButton(panel, 'Power strip').click()
    await new Promise((resolve) => setTimeout(resolve, 0))
    expect(calls.confirmations).toEqual([
      'Switch off Power strip? This also switches off Printer, Raspberry Pi and Filament dryer.',
    ])
  })
})

describe('printer power switch', () => {
  it('warns about the running print before switching off', async () => {
    const calls = createCalls()
    const panel = await createPanel(calls)
    await press(panel, 'button.power-switch')
    expect(calls.confirmations).toEqual(['A print is running. Switch off Printer power?'])
    expect(calls.powerSwitches).toEqual([false])
  })

  it('only asks when no print is running', async () => {
    const calls = createCalls()
    const panel = await createPanel(calls, { printerState: { ...printingState, state: 'ready' } })
    await press(panel, 'button.power-switch')
    expect(calls.confirmations).toEqual(['Switch off Printer power?'])
  })

  it('stays on when the question is declined', async () => {
    const calls = createCalls()
    const panel = await createPanel(calls, {}, false)
    await press(panel, 'button.power-switch')
    expect(calls.powerSwitches).toEqual([])
  })

  it('says why the switch did not work, and does not read the state again', async () => {
    const calls = createCalls()
    let reads = 0
    const panel = await createPanel(calls, {
      printerState: { ...printingState, state: 'ready' },
      switchPower: async () => {
        throw new HttpError(502, 'Bad Gateway', 'Home Assistant did not answer')
      },
      loadSwitches: async () => {
        reads += 1
        return []
      },
    })
    const readsAtStart = reads
    await press(panel, 'button.power-switch')
    await new Promise((resolve) => setTimeout(resolve, 0))
    await panel.updateComplete
    expect(panel.querySelector('.power-note')?.textContent).toBe('Home Assistant did not answer')
    expect(reads).toBe(readsAtStart)
  })

  it('cannot be pressed when Home Assistant cannot reach it', async () => {
    const calls = createCalls()
    const panel = await createPanel(calls, { power: { ...power, switch: 'unavailable' } })
    expect(panel.querySelector<HTMLButtonElement>('button.power-switch')!.disabled).toBe(true)
  })

  it('switches on without asking', async () => {
    const calls = createCalls()
    const panel = await createPanel(calls, { power: { ...power, switch: 'off' } })
    await press(panel, 'button.power-switch')
    expect(calls.confirmations).toEqual([])
    expect(calls.powerSwitches).toEqual([true])
  })
})

describe('auto power-off and switch descriptions', () => {
  const offAt = Date.parse('2026-10-27T15:20:00Z') / 1000
  const waiting: AutoPowerOffStatus = { enabled: true, idle_minutes: 30, off_at: offAt }
  const notWaiting: AutoPowerOffStatus = { enabled: true, idle_minutes: 30, off_at: null }

  async function settle(panel: PowerSection): Promise<void> {
    await new Promise((resolve) => setTimeout(resolve, 0))
    await panel.updateComplete
  }

  async function createAutoPowerOffPanel(
    status: () => Promise<AutoPowerOffStatus>,
    properties: Partial<PowerSection> = {},
  ): Promise<PowerSection> {
    const panel = await createPanel(createCalls(), {
      loadSwitches: async () => [],
      loadAutoPowerOff: status,
      ...properties,
    })
    await settle(panel)
    return panel
  }

  const readLine = (panel: PowerSection) =>
    panel.querySelector('[data-field="auto-power-off"]')?.textContent?.replace(/\s+/g, ' ').trim()

  it('says when the power goes off, under the printer power', async () => {
    const panel = await createAutoPowerOffPanel(async () => waiting)
    expect(readLine(panel)).toContain('Printer off at 15:20 (in 24 min)')
  })

  it('shows nothing when the power will not go off, or when the status cannot be read', async () => {
    const quiet = await createAutoPowerOffPanel(async () => notWaiting)
    expect(readLine(quiet)).toBeUndefined()
    document.body.replaceChildren()
    const unreadable = await createAutoPowerOffPanel(async () => {
      throw new Error('offline')
    })
    expect(readLine(unreadable)).toBeUndefined()
  })

  it('keeps the power on for an hour, and shows the new time', async () => {
    const postponed: number[] = []
    let status = waiting
    const panel = await createAutoPowerOffPanel(async () => status, {
      postponeAutoPowerOff: async (minutes) => {
        postponed.push(minutes)
        status = { ...waiting, off_at: offAt + 3600 }
      },
    })
    await press(panel, '[data-action="postpone-auto-power-off"]')
    await settle(panel)
    expect(postponed).toEqual([60])
    expect(readLine(panel)).toContain('Printer off at 16:20')
  })

  it('cancels the power-off, and the line goes away', async () => {
    let status = waiting
    let cancelled = 0
    const panel = await createAutoPowerOffPanel(async () => status, {
      cancelAutoPowerOff: async () => {
        cancelled += 1
        status = notWaiting
      },
    })
    await press(panel, '[data-action="cancel-auto-power-off"]')
    await settle(panel)
    expect(cancelled).toBe(1)
    expect(readLine(panel)).toBeUndefined()
  })

  it('puts the line under the printer power of the switch list as well', async () => {
    const printer: HomeAssistantSwitch = {
      key: 'printer-power',
      label: 'Printer power',
      entity_id: 'switch.plug',
      state: 'on',
      requires: null,
      is_printer: true,
      description: '',
    }
    const panel = await createAutoPowerOffPanel(async () => waiting, { loadSwitches: async () => [printer] })
    expect(readLine(panel)).toContain('Printer off at 15:20')
    expect(panel.querySelectorAll('[data-field="auto-power-off"]')).toHaveLength(1)
  })

  it('shows what a switch powers as the tooltip of its label', async () => {
    const dryer: HomeAssistantSwitch = {
      key: 'dryer',
      label: 'Dryer',
      entity_id: 'switch.dryer',
      state: 'off',
      requires: null,
      is_printer: false,
      description: 'Dries the filament',
    }
    const panel = await createAutoPowerOffPanel(async () => notWaiting, { loadSwitches: async () => [dryer] })
    const label = panel
      .querySelector<HTMLElement>('button[data-switch="dryer"]')!
      .closest('.parameter-row')!
      .querySelector<HTMLElement>('.parameter-label')!
    expect(label.title).toBe('Dries the filament')
  })
})
