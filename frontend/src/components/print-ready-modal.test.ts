import { afterEach, describe, expect, it } from 'vitest'
import type { Power, PrinterState, Spool } from '../types'
import './print-ready-modal'
import type { PrintReadyModal } from './print-ready-modal'

type Payload = { type: string; data: unknown }

const activeSpool = {
  id: 1,
  brand: 'Sunlu',
  material: 'PLA Plus',
  color: 'White',
  color_hex: '#F8FAFC',
  current_weight_g: 840,
  active: 1,
} as Spool
const otherSpool = {
  id: 2,
  brand: 'eSUN',
  material: 'PETG-CF',
  color: 'Antique Brass',
  color_hex: '#B08D57',
  current_weight_g: 120.4,
  active: 0,
} as Spool

interface Calls {
  started: string[]
  powerOns: number
  restarts: number
  events: number
  loaded: number[]
}

interface Setup {
  modal: PrintReadyModal
  calls: Calls
  send: (payload: Payload) => void
}

async function createModal(
  properties: Partial<PrintReadyModal> = {},
  failures: { start?: boolean; powerOn?: boolean } = {},
): Promise<Setup> {
  const calls: Calls = { started: [], powerOns: 0, restarts: 0, events: 0, loaded: [] }
  let send: (payload: Payload) => void = () => undefined
  const modal = document.createElement('print-ready-modal') as PrintReadyModal
  modal.loadSpools = async () => [activeSpool, otherSpool]
  modal.loadMetadata = async () => ({ filename: 'blade.gcode', size: 1, modified: 1 })
  modal.setLoadedSpool = async (identifier) => void calls.loaded.push(identifier)
  modal.requestStart = async (filename) => {
    calls.started.push(filename)
    if (failures.start && calls.started.length === 1) throw new Error('not ready')
  }
  modal.requestPowerOn = async () => {
    calls.powerOns += 1
    if (failures.powerOn) throw new Error('offline')
  }
  modal.requestFirmwareRestart = async () => void (calls.restarts += 1)
  modal.subscribeToPayloads = (handler) => {
    send = handler
    return () => undefined
  }
  modal.repeatEvery = () => () => undefined
  modal.addEventListener('print-started', () => (calls.events += 1))
  Object.assign(modal, properties)
  document.body.appendChild(modal)
  await modal.updateComplete
  return { modal, calls, send: (payload) => send(payload) }
}

async function settle(modal: PrintReadyModal): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, 0))
  await modal.updateComplete
  await new Promise((resolve) => setTimeout(resolve, 0))
  await modal.updateComplete
}

async function click(modal: PrintReadyModal, selector: string): Promise<void> {
  modal.querySelector<HTMLElement>(selector)?.click()
  await settle(modal)
}

function readText(modal: PrintReadyModal, selector: string): string {
  return modal.querySelector(selector)?.textContent?.replace(/\s+/g, ' ').trim() ?? ''
}

afterEach(() => {
  document.body.replaceChildren()
})

describe('confirming a print', () => {
  it('is closed until a print is asked for', async () => {
    const { modal } = await createModal()
    expect(modal.querySelector('.ready-dialog')).toBeNull()
  })

  it('shows the file and the spool in use, and asks if the bed is clear', async () => {
    const { modal } = await createModal()
    void modal.tryPrint('blade.gcode')
    await settle(modal)
    expect(readText(modal, '.ready-file')).toBe('blade.gcode')
    expect(readText(modal, '[data-check="spool"]')).toContain('Sunlu PLA Plus')
    expect(readText(modal, '[data-check="bed"]')).toContain('Bed is clear')
  })

  it('shows the spool select as a label, a color dot, the name, the grams left and a hint', async () => {
    const { modal } = await createModal()
    void modal.tryPrint('blade.gcode')
    await settle(modal)
    expect(readText(modal, '.ready-spool .ready-label')).toBe('Spool')
    expect(modal.querySelector<HTMLElement>('.ready-spool .spool-dot')?.style.background).toBe('rgb(248, 250, 252)')
    expect(readText(modal, '.ready-spool-name')).toBe('Sunlu PLA Plus White')
    expect(readText(modal, '.ready-spool-remaining')).toBe('840 g left')
    expect(readText(modal, '.ready-spool-hint')).toBe('The loaded spool is chosen first; the print is booked on it.')
    expect(modal.querySelector('.ready-spool select')).not.toBeNull()
  })

  it('keeps the native select labelled for keyboard and screen reader users', async () => {
    const { modal } = await createModal()
    void modal.tryPrint('blade.gcode')
    await settle(modal)
    expect(modal.querySelector('.ready-spool select')?.getAttribute('aria-label')).toBe('Spool')
    expect(modal.querySelector('.ready-spool-field')?.getAttribute('aria-hidden')).toBe('true')
  })

  it('prints nothing when cancelled', async () => {
    const { modal, calls } = await createModal()
    void modal.tryPrint('blade.gcode')
    await settle(modal)
    await click(modal, 'button.cancel-button')
    expect(calls.started).toEqual([])
    expect(modal.querySelector('.ready-dialog')).toBeNull()
  })

  it('closes with Escape and when the backdrop is pressed', async () => {
    const { modal } = await createModal()
    void modal.tryPrint('blade.gcode')
    await settle(modal)
    document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
    await settle(modal)
    expect(modal.querySelector('.ready-dialog')).toBeNull()
    void modal.tryPrint('blade.gcode')
    await settle(modal)
    await click(modal, '.ready-overlay')
    expect(modal.querySelector('.ready-dialog')).toBeNull()
  })

  it('starts the print and reports it', async () => {
    const { modal, calls } = await createModal()
    void modal.tryPrint('blade.gcode')
    await settle(modal)
    await click(modal, 'button.start-button')
    expect(calls.started).toEqual(['blade.gcode'])
    expect(calls.events).toBe(1)
    expect(modal.querySelector('.ready-dialog')).toBeNull()
  })
})

describe('choosing the spool', () => {
  async function open(properties: Partial<PrintReadyModal> = {}): Promise<Setup> {
    const setup = await createModal(properties)
    void setup.modal.tryPrint('blade.gcode')
    await settle(setup.modal)
    return setup
  }

  async function choose(modal: PrintReadyModal, identifier: string): Promise<void> {
    const select = modal.querySelector('select') as HTMLSelectElement
    select.value = identifier
    select.dispatchEvent(new Event('change'))
    await settle(modal)
  }

  const slicedFor = (filament_type: string) => async () => ({
    filename: 'blade.gcode',
    size: 1,
    modified: 1,
    filament_type,
  })

  it('has the loaded spool selected and does not save it again', async () => {
    const { modal, calls } = await open()
    expect((modal.querySelector('select') as HTMLSelectElement).value).toBe('1')
    await click(modal, 'button.start-button')
    expect(calls.loaded).toEqual([])
    expect(calls.started).toEqual(['blade.gcode'])
  })

  it('loads the chosen spool before the print starts', async () => {
    const order: string[] = []
    const { modal } = await open({
      setLoadedSpool: async (identifier) => void order.push(`load ${identifier}`),
      requestStart: async () => void order.push('start'),
    })
    await choose(modal, '2')
    await click(modal, 'button.start-button')
    expect(order).toEqual(['load 2', 'start'])
  })

  it('does not start the print when the spool cannot be saved', async () => {
    const { modal, calls } = await open({
      setLoadedSpool: async () => {
        throw new Error('offline')
      },
    })
    await choose(modal, '2')
    await click(modal, 'button.start-button')
    expect(calls.started).toEqual([])
    expect(readText(modal, '.ready-spool-error')).toBe('Could not save the spool')
  })

  it('says when no spool is loaded', async () => {
    const { modal, calls } = await open({ loadSpools: async () => [otherSpool] })
    expect(readText(modal, 'option:checked')).toBe('No spool loaded')
    await click(modal, 'button.start-button')
    expect(calls.loaded).toEqual([])
    expect(calls.started).toEqual(['blade.gcode'])
  })

  it('warns when the file is sliced for another material', async () => {
    const { modal } = await open({ loadMetadata: slicedFor('PETG') })
    expect(readText(modal, '.ready-warning')).toBe('This file is sliced for PETG, the spool is PLA Plus.')
    await choose(modal, '2')
    expect(modal.querySelector('.ready-warning')).toBeNull()
  })

  it('shows the chosen spool in the drawn field', async () => {
    const { modal } = await open()
    await choose(modal, '2')
    expect(readText(modal, '.ready-spool-name')).toBe('eSUN PETG-CF Antique Brass')
    expect(readText(modal, '.ready-spool-remaining')).toBe('120 g left')
    expect(modal.querySelector<HTMLElement>('.ready-spool .spool-dot')?.style.background).toBe('rgb(176, 141, 87)')
  })

  it('shows no tag when no spool is loaded', async () => {
    const { modal } = await open({ loadSpools: async () => [otherSpool] })
    expect(readText(modal, '.ready-spool-name')).toBe('No spool loaded')
    expect(modal.querySelector('.ready-spool-remaining')).toBeNull()
  })

  it('does not warn for the same material under another name', async () => {
    const { modal } = await open({ loadMetadata: slicedFor('PLA;PLA') })
    expect(modal.querySelector('.ready-warning')).toBeNull()
  })
})

describe('getting the printer ready', () => {
  async function openAfterFailedStart(failures = {}): Promise<Setup> {
    const setup = await createModal({}, { start: true, ...failures })
    void setup.modal.tryPrint('blade.gcode')
    await settle(setup.modal)
    await click(setup.modal, 'button.start-button')
    return setup
  }

  it('offers to switch the power on when the printer is off', async () => {
    const { modal } = await openAfterFailedStart()
    expect(readText(modal, '.ready-step')).toContain('Printer power is off')
  })

  it('switches the power on, waits, and offers a firmware restart once it is on', async () => {
    const { modal, calls, send } = await openAfterFailedStart()
    await click(modal, 'button.power-on-button')
    expect(calls.powerOns).toBe(1)
    expect(readText(modal, '.ready-step')).toContain('Waiting for the printer to start')
    send({ type: 'power', data: { watts: 5, eur_per_kwh: 0.16, switch: 'on' } as Power })
    await settle(modal)
    expect(readText(modal, '.ready-step')).toContain('Klipper is not connected')
  })

  it('starts the print when Klipper is ready after a firmware restart', async () => {
    const { modal, calls, send } = await openAfterFailedStart()
    send({ type: 'power', data: { watts: 5, eur_per_kwh: 0.16, switch: 'on' } as Power })
    await settle(modal)
    await click(modal, 'button.restart-button')
    expect(calls.restarts).toBe(1)
    send({ type: 'printer_state', data: { state: 'standby' } as PrinterState })
    await settle(modal)
    expect(calls.started).toEqual(['blade.gcode', 'blade.gcode'])
    expect(modal.querySelector('.ready-dialog')).toBeNull()
  })

  it('does not start a print that was dismissed while waiting for Klipper', async () => {
    const { modal, calls, send } = await openAfterFailedStart()
    send({ type: 'power', data: { watts: 5, eur_per_kwh: 0.16, switch: 'on' } as Power })
    await settle(modal)
    await click(modal, 'button.restart-button')
    await click(modal, 'button.cancel-button')
    send({ type: 'printer_state', data: { state: 'standby' } as PrinterState })
    await settle(modal)
    expect(calls.started).toEqual(['blade.gcode'])
    expect(calls.events).toBe(0)
  })

  it('says so when the printer cannot be reached', async () => {
    const { modal } = await openAfterFailedStart({ powerOn: true })
    await click(modal, 'button.power-on-button')
    expect(readText(modal, '.ready-step')).toContain('Could not reach the printer')
  })
})
