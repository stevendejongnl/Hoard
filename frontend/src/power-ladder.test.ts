import { describe, expect, it } from 'vitest'
import {
  describeHeader,
  describeMainButton,
  describeShutdownPlan,
  describeStep,
  formatElapsed,
  offersShutDownAsWell,
} from './power-ladder'
import type { HomeAssistantSwitch, PowerSequence, PowerStep, PowerStepState } from './types'

function step(label: string, state: PowerStepState, extra: Partial<PowerStep> = {}): PowerStep {
  const isOn = state === 'ready' || state === 'on'
  const key = label.toLowerCase().replaceAll(' ', '-')
  return { key, label, wait: '', shuts_down_host: false, switch: isOn ? 'on' : 'off', state, ...extra }
}

const strip = (state: PowerStepState) => step('Power strip', state)
const pi = (state: PowerStepState) => step('Raspberry Pi', state, { wait: 'moonraker', shuts_down_host: true })
const printer = (state: PowerStepState) => step('Printer', state, { wait: 'klipper' })

function sequence(
  phase: PowerSequence['phase'],
  steps: PowerStep[],
  extra: Partial<PowerSequence> = {},
): PowerSequence {
  return { phase, steps, elapsed_seconds: null, started_in_seconds: null, error: '', failed_run: null, ...extra }
}

const words = (value: PowerSequence) => value.steps.map((item, index) => describeStep(value, index).status)

describe('the header and the button', () => {
  it('names each phase', () => {
    expect(describeHeader(sequence('standby', []))).toBe('Standby')
    expect(describeHeader(sequence('starting', [], { elapsed_seconds: 24 }))).toBe('Starting · 0:24')
    expect(describeHeader(sequence('ready', [], { started_in_seconds: 68 }))).toBe('Ready · started in 1:08')
    expect(describeHeader(sequence('ready', []))).toBe('Ready')
    expect(describeHeader(sequence('printing', []))).toBe('Printing')
    expect(describeHeader(sequence('shutting_down', [], { elapsed_seconds: 18 }))).toBe('Shutting down · 0:18')
    expect(describeHeader(sequence('failed', [], { failed_run: 'starting' }))).toBe('Start failed')
    expect(describeHeader(sequence('failed', [], { failed_run: 'shutting_down' }))).toBe('Shutdown failed')
  })

  it('offers what can be done in each phase', () => {
    const button = (phase: PowerSequence['phase']) => describeMainButton(sequence(phase, []))
    expect(button('standby')).toEqual({ label: 'Start printer', action: 'start', isPrimary: true, isDisabled: false })
    expect(button('starting')).toMatchObject({ label: 'Stop starting', action: 'stop' })
    expect(button('ready')).toMatchObject({ label: 'Shut down', action: 'shut-down', isDisabled: false })
    expect(button('printing')).toMatchObject({ label: 'Shut down', isDisabled: true })
    expect(button('shutting_down')).toMatchObject({ label: 'Keep on', action: 'stop' })
    expect(button('failed')).toMatchObject({ label: 'Try again', action: 'start', isPrimary: true })
    expect(describeMainButton(sequence('failed', [], { failed_run: 'shutting_down' })).action).toBe('shut-down')
  })

  it('offers to shut down as well when the printer is off but more than the first switch is on', () => {
    expect(offersShutDownAsWell(sequence('standby', [strip('ready'), pi('ready'), printer('off')]))).toBe(true)
    expect(offersShutDownAsWell(sequence('standby', [strip('ready'), pi('off'), printer('off')]))).toBe(false)
    expect(offersShutDownAsWell(sequence('ready', [strip('ready'), pi('ready'), printer('ready')]))).toBe(false)
  })

  it('writes elapsed time as minutes and seconds', () => {
    expect(formatElapsed(5)).toBe('0:05')
    expect(formatElapsed(190)).toBe('3:10')
  })
})

describe('the words of the steps', () => {
  it('says what each step needs when everything is off', () => {
    expect(words(sequence('standby', [strip('ready'), pi('off'), printer('off')]))).toEqual([
      'on',
      'off',
      'needs Raspberry Pi',
    ])
  })

  it('says what it waits for while starting, and what comes next', () => {
    const starting = sequence('starting', [strip('ready'), pi('waiting'), printer('off')])
    expect(words(starting)).toEqual(['on', 'booting · waiting for Moonraker', 'next'])
    expect(describeStep(starting, 1).tone).toBe('busy')
  })

  it('says what answers when everything is ready', () => {
    expect(words(sequence('ready', [strip('ready'), pi('ready'), printer('ready')]))).toEqual([
      'on',
      'ready · Moonraker answers',
      'ready · Klipper ready',
    ])
    expect(words(sequence('printing', [strip('ready'), pi('ready'), printer('ready')]))).toEqual([
      'on',
      'ready',
      'ready · printing',
    ])
  })

  it('says what it waits for while shutting down', () => {
    expect(words(sequence('shutting_down', [strip('ready'), pi('shutting_down'), printer('off')]))).toEqual([
      'on',
      'shutting down · waiting until it is gone',
      'off',
    ])
  })

  it('shows the failure on its step and that the later ones did not start', () => {
    const failed = sequence('failed', [strip('ready'), pi('failed'), printer('off')], {
      error: 'no answer from Moonraker after 3 min',
      failed_run: 'starting',
    })
    expect(words(failed)).toEqual(['on', 'no answer from Moonraker after 3 min', 'not started'])
    expect(describeStep(failed, 1).tone).toBe('fail')
  })

  it('says that a powered computer does not answer', () => {
    expect(words(sequence('standby', [strip('ready'), pi('on'), printer('off')]))[1]).toBe(
      'on · no answer from Moonraker',
    )
  })
})

describe('the plan of a shutdown', () => {
  const dryer: HomeAssistantSwitch = {
    key: 'filament-dryer',
    label: 'Filament dryer',
    entity_id: 'switch.dryer',
    state: 'on',
    requires: 'power-strip',
    is_printer: false,
    description: '',
  }
  const ready = sequence('ready', [strip('ready'), pi('ready'), printer('ready')])

  it('lists the steps and names what else goes off', () => {
    expect(describeShutdownPlan(ready, [dryer])).toEqual({
      steps: [
        'Switch the printer off',
        'Shut the Raspberry Pi down and wait until it is gone',
        'Cut the power of Raspberry Pi, Filament dryer and Power strip',
      ],
      note: 'Filament dryer is on. It goes off with Power strip.',
    })
  })

  it('leaves out what is not there', () => {
    expect(describeShutdownPlan(sequence('ready', [printer('ready')]), [])).toEqual({
      steps: ['Switch the printer off'],
      note: '',
    })
  })
})
