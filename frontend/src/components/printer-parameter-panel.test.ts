import { afterEach, describe, expect, it } from 'vitest'
import type { PiStats, Power, PrinterState, Temps } from '../types'
import './printer-parameter-panel'
import type { PrinterParameterPanel } from './printer-parameter-panel'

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
const temperatures: Temps = { hotend_actual: 204.9, hotend_target: 205, bed_actual: 60, bed_target: 60 }
const power: Power = { watts: 109, eur_per_kwh: 0.16, switch: 'on' }
const piStats: PiStats = { cpu_temp: 37.6, cpu_load: 3.9, memory_pct: 32.1, disk_pct: 66.2, uptime_s: 85140 }

interface Calls {
  paused: number
  resumed: number
  cancelled: number
  confirmations: string[]
}

async function createPanel(
  calls: Calls,
  properties: Partial<PrinterParameterPanel> = {},
  isConfirmed = true,
): Promise<PrinterParameterPanel> {
  const panel = document.createElement('printer-parameter-panel') as PrinterParameterPanel
  panel.printerState = printingState
  panel.temperatures = temperatures
  panel.power = power
  panel.piStats = piStats
  panel.estimatedSeconds = 12840
  panel.now = () => new Date('2026-10-27T14:56:00Z').getTime()
  panel.timeZone = 'UTC'
  panel.pausePrint = async () => void (calls.paused += 1)
  panel.resumePrint = async () => void (calls.resumed += 1)
  panel.cancelPrint = async () => void (calls.cancelled += 1)
  panel.confirmAction = async (message) => {
    calls.confirmations.push(message)
    return isConfirmed
  }
  Object.assign(panel, properties)
  document.body.appendChild(panel)
  await panel.updateComplete
  return panel
}

function createCalls(): Calls {
  return { paused: 0, resumed: 0, cancelled: 0, confirmations: [] }
}

function readField(panel: PrinterParameterPanel, name: string): string {
  return panel.querySelector(`[data-field="${name}"]`)?.textContent?.trim() ?? ''
}

async function press(panel: PrinterParameterPanel, selector: string): Promise<void> {
  panel.querySelector<HTMLElement>(selector)?.click()
  await panel.updateComplete
}

afterEach(() => {
  document.body.replaceChildren()
})

describe('print job section', () => {
  it('shows the file and the progress of the print', async () => {
    const panel = await createPanel(createCalls())
    const file = panel.querySelector('.print-file-line')
    expect(file?.textContent).toBe('Piedistallo+per+lego+F1+2Posti.gcode')
    expect(file?.getAttribute('title')).toBe('Piedistallo+per+lego+F1+2Posti.gcode')
    expect(readField(panel, 'progress')).toBe('1.8%')
    expect(readField(panel, 'elapsed')).toBe('6m 55s')
  })

  it('works out the remaining time and finish time from the estimate of the file', async () => {
    const panel = await createPanel(createCalls())
    expect(readField(panel, 'remaining')).toBe('3h 27m')
    expect(readField(panel, 'finish')).toBe('18:23')
  })

  it('shows speed, filament and layer', async () => {
    const panel = await createPanel(createCalls())
    expect(readField(panel, 'speed')).toBe('30mm/s')
    expect(readField(panel, 'filament')).toBe('0.66m')
    expect(readField(panel, 'layer')).toBe('—')
  })

  it('shows the layer when the printer reports it', async () => {
    const panel = await createPanel(createCalls(), { printerState: { ...printingState, layer: 12, layer_total: 180 } })
    expect(readField(panel, 'layer')).toBe('12 / 180')
  })

  it('has no values and no buttons when nothing is printing', async () => {
    const panel = await createPanel(createCalls(), { printerState: { ...printingState, state: 'standby' } })
    expect(readField(panel, 'progress')).toBe('—')
    expect(panel.querySelector('button.pause-button')).toBeNull()
  })
})

describe('temperature and Raspberry Pi sections', () => {
  it('shows the actual and target temperature of each heater and their status', async () => {
    const panel = await createPanel(createCalls())
    expect(readField(panel, 'hotend-actual')).toBe('204.9')
    expect(readField(panel, 'hotend-target')).toBe('205')
    expect(readField(panel, 'bed-actual')).toBe('60.0')
    expect(readField(panel, 'bed-target')).toBe('60')
    expect(panel.querySelector('.temperature-status')?.textContent).toBe('at target')
  })

  it('shows the statistics of the Raspberry Pi', async () => {
    const panel = await createPanel(createCalls())
    expect(readField(panel, 'cpu-temperature')).toBe('37.6°C')
    expect(readField(panel, 'cpu-load')).toBe('3.9%')
    expect(readField(panel, 'memory')).toBe('32.1%')
    expect(readField(panel, 'disk')).toBe('66.2%')
    expect(readField(panel, 'uptime')).toBe('23h 39m')
  })
})

describe('read-only values', () => {
  it('are not drawn as input fields', async () => {
    const panel = await createPanel(createCalls())
    expect(panel.querySelector('.value-field')).toBeNull()
    expect(panel.querySelector('[data-field="progress"]')?.classList.contains('value-readout')).toBe(true)
  })

  it('orders the print job in pairs that share a row, with short labels', async () => {
    const panel = await createPanel(createCalls())
    const labels = [...panel.querySelectorAll('.print-job-fields .parameter-label')].map((label) => label.textContent)
    expect(labels).toEqual(['Progress', 'Layer', 'Elapsed', 'Left', 'Finish', 'Speed', 'Filament used'])
  })

  it('keeps one value on a row, with the long labels, on a phone', async () => {
    const panel = await createPanel(createCalls(), { isPhoneLayout: true })
    const labels = [...panel.querySelectorAll('.print-job-fields .parameter-label')].map((label) => label.textContent)
    expect(labels).toEqual(['Progress', 'Elapsed', 'Remaining', 'Finish at', 'Speed', 'Filament used', 'Layer'])
  })
})

describe('print buttons', () => {
  it('pauses the print', async () => {
    const calls = createCalls()
    const panel = await createPanel(calls)
    expect(panel.querySelector('button.pause-button')?.textContent?.trim()).toBe('Pause print')
    await press(panel, 'button.pause-button')
    expect(calls.paused).toBe(1)
  })

  it('resumes a paused print', async () => {
    const calls = createCalls()
    const panel = await createPanel(calls, { printerState: { ...printingState, state: 'paused' } })
    expect(panel.querySelector('button.pause-button')?.textContent?.trim()).toBe('Resume print')
    await press(panel, 'button.pause-button')
    expect(calls.resumed).toBe(1)
  })

  it('cancels the print after a confirmation', async () => {
    const calls = createCalls()
    const panel = await createPanel(calls)
    await press(panel, 'button.cancel-button')
    expect(calls.confirmations).toEqual(['Cancel this print?'])
    expect(calls.cancelled).toBe(1)
  })

  it('keeps printing when the cancel is not confirmed', async () => {
    const calls = createCalls()
    const panel = await createPanel(calls, {}, false)
    await press(panel, 'button.cancel-button')
    expect(calls.cancelled).toBe(0)
  })
})

describe('phone layout', () => {
  function readSectionTitles(panel: PrinterParameterPanel): (string | undefined)[] {
    return [...panel.querySelectorAll('.section-header')].map(
      (header) => header.querySelector('.section-title')?.textContent ?? header.textContent?.trim(),
    )
  }

  it('starts with power, because that is what a phone reaches for', async () => {
    const panel = await createPanel(createCalls(), { isPhoneLayout: true })
    expect(readSectionTitles(panel)).toEqual(['Power & energy', 'Print job', 'Temperatures', 'Raspberry Pi'])
  })

  it('leaves pause and cancel to the print summary', async () => {
    const panel = await createPanel(createCalls(), { isPhoneLayout: true })
    expect(panel.querySelector('.parameter-footer')).toBeNull()
  })

  it('leaves power to the right column otherwise, and keeps the buttons', async () => {
    const panel = await createPanel(createCalls())
    expect(readSectionTitles(panel)).toEqual(['Print job', 'Temperatures', 'Raspberry Pi'])
    expect(panel.querySelector('.parameter-footer')).not.toBeNull()
  })
})

describe('power section', () => {
  it('hands the power, the print and the clock to the power section on a phone', async () => {
    const panel = await createPanel(createCalls(), { isPhoneLayout: true })
    const section = panel.querySelector('power-section')!
    expect(section.power).toEqual(power)
    expect(section.printerState).toEqual(printingState)
    expect(section.timeZone).toBe('UTC')
    expect(section.now()).toBe(panel.now())
  })
})
