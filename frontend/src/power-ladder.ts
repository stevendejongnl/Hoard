/** The words of the power section: what the header, the button, each step and the shutdown question say. */

import { joinLabels, findDependentSwitches } from './switch-dependencies'
import type { HomeAssistantSwitch, PowerSequence, PowerStep } from './types'

export type PowerAction = 'start' | 'shut-down' | 'stop'
export type StepTone = 'ok' | 'busy' | 'fail' | 'off'

export interface MainButton {
  label: string
  action: PowerAction
  isPrimary: boolean
  isDisabled: boolean
}

export interface StepWords {
  status: string
  tone: StepTone
}

export interface ShutdownPlan {
  steps: string[]
  note: string
}

const SECONDS_PER_MINUTE = 60

export function formatElapsed(seconds: number): string {
  const minutes = Math.floor(seconds / SECONDS_PER_MINUTE)
  return `${minutes}:${String(seconds % SECONDS_PER_MINUTE).padStart(2, '0')}`
}

function withElapsed(title: string, seconds: number | null): string {
  return seconds === null ? title : `${title} · ${formatElapsed(seconds)}`
}

export function describeHeader(sequence: PowerSequence): string {
  switch (sequence.phase) {
    case 'starting':
      return withElapsed('Starting', sequence.elapsed_seconds)
    case 'shutting_down':
      return withElapsed('Shutting down', sequence.elapsed_seconds)
    case 'ready':
      if (sequence.started_in_seconds === null) return 'Ready'
      return `Ready · started in ${formatElapsed(sequence.started_in_seconds)}`
    case 'printing':
      return 'Printing'
    case 'failed':
      return sequence.failed_run === 'shutting_down' ? 'Shutdown failed' : 'Start failed'
    default:
      return 'Standby'
  }
}

function button(label: string, action: PowerAction, isPrimary = false, isDisabled = false): MainButton {
  return { label, action, isPrimary, isDisabled }
}

export function describeMainButton(sequence: PowerSequence): MainButton {
  switch (sequence.phase) {
    case 'starting':
      return button('Stop starting', 'stop')
    case 'shutting_down':
      return button('Keep on', 'stop')
    case 'ready':
      return button('Shut down', 'shut-down')
    case 'printing':
      return button('Shut down', 'shut-down', false, true)
    case 'failed':
      return button('Try again', sequence.failed_run === 'shutting_down' ? 'shut-down' : 'start', true)
    default:
      return button('Start printer', 'start', true)
  }
}

/** The printer is off while a computer it needs is still on, as after an automatic power-off. */
export function offersShutDownAsWell(sequence: PowerSequence): boolean {
  return sequence.phase === 'standby' && sequence.steps.slice(1).some((step) => step.switch === 'on')
}

function describeWaiting(step: PowerStep): string {
  if (step.wait === 'moonraker') return 'booting · waiting for Moonraker'
  return step.wait === 'klipper' ? 'waiting for Klipper' : 'switching on'
}

function describeShuttingDown(step: PowerStep): string {
  return step.shuts_down_host ? 'shutting down · waiting until it is gone' : 'switching off'
}

function describeReady(sequence: PowerSequence, index: number): string {
  const step = sequence.steps[index]
  if (!step.wait) return 'on'
  if (sequence.phase === 'printing' && index === sequence.steps.length - 1) return 'ready · printing'
  if (sequence.phase !== 'ready') return 'ready'
  return step.wait === 'moonraker' ? 'ready · Moonraker answers' : 'ready · Klipper ready'
}

function describeOff(sequence: PowerSequence, index: number): string {
  const before = sequence.steps.slice(0, index)
  if (before.some((step) => step.state === 'failed') && sequence.failed_run === 'starting') return 'not started'
  if (sequence.phase === 'starting' && before.at(-1)?.state === 'waiting') return 'next'
  if (sequence.phase === 'shutting_down') return 'off'
  const needed = before.at(-1)
  return needed && needed.switch !== 'on' ? `needs ${needed.label}` : 'off'
}

export function describeStep(sequence: PowerSequence, index: number): StepWords {
  const step = sequence.steps[index]
  switch (step.state) {
    case 'waiting':
      return { status: describeWaiting(step), tone: 'busy' }
    case 'shutting_down':
      return { status: describeShuttingDown(step), tone: 'busy' }
    case 'failed':
      return { status: sequence.error, tone: 'fail' }
    case 'ready':
      return { status: describeReady(sequence, index), tone: 'ok' }
    case 'on':
      return {
        status: step.wait === 'moonraker' ? 'on · no answer from Moonraker' : 'on · Klipper not ready',
        tone: 'busy',
      }
    default:
      return { status: describeOff(sequence, index), tone: 'off' }
  }
}

/** What goes off beside the chain: it hangs on the first switch and is on now. */
function findOthersThatGoOff(sequence: PowerSequence, switches: HomeAssistantSwitch[]): string[] {
  const chainKeys = sequence.steps.map((step) => step.key)
  return findDependentSwitches(switches, chainKeys[0])
    .filter((item) => !chainKeys.includes(item.key) && item.state === 'on')
    .map((item) => item.label)
}

export function describeShutdownPlan(sequence: PowerSequence, switches: HomeAssistantSwitch[]): ShutdownPlan {
  const needed = sequence.steps.slice(0, -1)
  const hosts = [...needed].reverse().filter((step) => step.shuts_down_host)
  const others = needed.length ? findOthersThatGoOff(sequence, switches) : []
  const [first, ...between] = needed.map((step) => step.label)
  const cut = first ? [...between.reverse(), ...others, first] : []
  const steps = [
    'Switch the printer off',
    ...hosts.map((step) => `Shut the ${step.label} down and wait until it is gone`),
    ...(cut.length ? [`Cut the power of ${joinLabels(cut)}`] : []),
  ]
  const verb = others.length > 1 ? 'are on. They go' : 'is on. It goes'
  const note = others.length ? `${joinLabels(others)} ${verb} off with ${first}.` : ''
  return { steps, note }
}
