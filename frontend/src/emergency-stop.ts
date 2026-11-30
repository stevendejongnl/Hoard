import { emergencyStop } from './api'
import { askForConfirmation } from './components/confirmation-dialog'

const CONFIRMATION = 'Emergency stop? This will halt all motion immediately.'
const FAILURE = 'Emergency stop failed. Check the printer connection.'

export interface EmergencyStopActions {
  confirm: (message: string) => Promise<boolean>
  stop: () => Promise<unknown>
  reportFailure: (message: string) => void
}

export const EMERGENCY_STOP_ACTIONS: EmergencyStopActions = {
  confirm: askForConfirmation,
  stop: () => emergencyStop(),
  reportFailure: (message) => window.alert(message),
}

/** Halts the printer after the person says yes, and says so when that did not work. */
export async function requestEmergencyStop({ confirm, stop, reportFailure }: EmergencyStopActions): Promise<void> {
  if (!(await confirm(CONFIRMATION))) return
  try {
    await stop()
  } catch {
    reportFailure(FAILURE)
  }
}
