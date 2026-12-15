import { describe, expect, it } from 'vitest'
import { ServerSentEventsClient } from './server-sent-events-client'
import type { ConnectionStatus } from './server-sent-events-client'

const RECONNECT_DELAY_MILLISECONDS = 3000

class FakeEventSource {
  onopen: (() => void) | null = null
  onerror: (() => void) | null = null
  isClosed = false
  private listeners = new Map<string, (event: MessageEvent) => void>()

  constructor(readonly url: string) {}

  addEventListener(name: string, listener: (event: MessageEvent) => void): void {
    this.listeners.set(name, listener)
  }

  close(): void {
    this.isClosed = true
  }

  open(): void {
    this.onopen?.()
  }

  fail(): void {
    this.onerror?.()
  }

  receive(name: string, text: string): void {
    this.listeners.get(name)?.({ data: text } as MessageEvent)
  }
}

class FakeTimers {
  scheduled: Array<{ callback: () => void; delayMilliseconds: number; isCancelled: boolean }> = []

  schedule = (callback: () => void, delayMilliseconds: number) => {
    const timer = { callback, delayMilliseconds, isCancelled: false }
    this.scheduled.push(timer)
    return timer
  }

  cancel = (timer: unknown) => {
    ;(timer as { isCancelled: boolean }).isCancelled = true
  }

  runLast(): void {
    this.scheduled[this.scheduled.length - 1].callback()
  }
}

function createClient() {
  const reportedErrors: unknown[] = []
  const eventSources: FakeEventSource[] = []
  const timers = new FakeTimers()
  let currentTime = 1000
  const client = new ServerSentEventsClient({
    createEventSource: (url) => {
      const eventSource = new FakeEventSource(url)
      eventSources.push(eventSource)
      return eventSource
    },
    scheduleTimer: timers.schedule,
    cancelTimer: timers.cancel,
    now: () => currentTime,
    reportError: (error) => reportedErrors.push(error),
  })
  return { client, eventSources, timers, reportedErrors, advanceTimeTo: (time: number) => (currentTime = time) }
}

describe('ServerSentEventsClient status', () => {
  it('starts disconnected without any message', () => {
    expect(createClient().client.status).toEqual({ isConnected: false, lastMessageAt: 0 })
  })

  it('connects to the stream once, even when connect is called twice', () => {
    const { client, eventSources } = createClient()
    client.connect()
    client.connect()
    expect(eventSources).toHaveLength(1)
    expect(eventSources[0].url).toBe('/stream')
  })

  it('becomes connected when the stream opens', () => {
    const { client, eventSources } = createClient()
    client.connect()
    eventSources[0].open()
    expect(client.status.isConnected).toBe(true)
  })

  it('records the time of the last message and stays connected', () => {
    const { client, eventSources, advanceTimeTo } = createClient()
    client.connect()
    advanceTimeTo(5000)
    eventSources[0].receive('temps', JSON.stringify({ hotend_actual: 204.9 }))
    expect(client.status).toEqual({ isConnected: true, lastMessageAt: 5000 })
  })

  it('becomes disconnected, closes the stream and schedules a reconnect when the stream fails', () => {
    const { client, eventSources, timers } = createClient()
    client.connect()
    eventSources[0].open()
    eventSources[0].fail()
    expect(client.status.isConnected).toBe(false)
    expect(eventSources[0].isClosed).toBe(true)
    expect(timers.scheduled[0].delayMilliseconds).toBe(RECONNECT_DELAY_MILLISECONDS)
  })

  it('opens a new stream when the scheduled reconnect runs', () => {
    const { client, eventSources, timers } = createClient()
    client.connect()
    eventSources[0].fail()
    timers.runLast()
    expect(eventSources).toHaveLength(2)
  })

  it('stops, closes the stream and cancels a pending reconnect when disconnected on purpose', () => {
    const { client, eventSources, timers } = createClient()
    client.connect()
    eventSources[0].fail()
    client.disconnect()
    expect(timers.scheduled[0].isCancelled).toBe(true)
    expect(client.status.isConnected).toBe(false)
  })
})

describe('ServerSentEventsClient subscriptions', () => {
  it('passes parsed events to subscribers by type', () => {
    const { client, eventSources } = createClient()
    const received: unknown[] = []
    client.subscribe((payload) => received.push(payload))
    client.connect()
    eventSources[0].receive('power', JSON.stringify({ watts: 109 }))
    expect(received).toEqual([{ type: 'power', data: { watts: 109 } }])
  })

  it('ignores a message that is not valid JSON', () => {
    const { client, eventSources } = createClient()
    const received: unknown[] = []
    client.subscribe((payload) => received.push(payload))
    client.connect()
    eventSources[0].receive('power', 'not json')
    expect(received).toEqual([])
    expect(client.status.lastMessageAt).toBe(0)
  })

  it('stops passing events after unsubscribing', () => {
    const { client, eventSources } = createClient()
    const received: unknown[] = []
    const unsubscribe = client.subscribe((payload) => received.push(payload))
    client.connect()
    unsubscribe()
    eventSources[0].receive('power', JSON.stringify({ watts: 109 }))
    expect(received).toEqual([])
  })

  it('tells a new status subscriber the current status immediately', () => {
    const { client } = createClient()
    const statuses: ConnectionStatus[] = []
    client.subscribeToStatus((status) => statuses.push(status))
    expect(statuses).toEqual([{ isConnected: false, lastMessageAt: 0 }])
  })

  it('tells status subscribers about every change until they unsubscribe', () => {
    const { client, eventSources } = createClient()
    const statuses: ConnectionStatus[] = []
    const unsubscribe = client.subscribeToStatus((status) => statuses.push(status))
    client.connect()
    eventSources[0].open()
    unsubscribe()
    eventSources[0].fail()
    expect(statuses.map((status) => status.isConnected)).toEqual([false, true])
  })
})

describe('ServerSentEventsClient detection events', () => {
  it('hands on what the print failure watcher announces', () => {
    const { client, eventSources } = createClient()
    const received: unknown[] = []
    client.subscribe((payload) => received.push(payload))
    client.connect()
    eventSources[0].receive('detection', JSON.stringify({ state: 'alert', score: 0.84 }))
    expect(received).toEqual([{ type: 'detection', data: { state: 'alert', score: 0.84 } }])
  })
})

describe('ServerSentEventsClient control access events', () => {
  it('hands on who asked to control the printer and who may', () => {
    const { client, eventSources } = createClient()
    const received: unknown[] = []
    client.subscribe((payload) => received.push(payload))
    client.connect()
    const snapshot = { pending: [{ id: 'a', client: 'claude', reason: '', expires_at: 5 }], granted: [] }
    eventSources[0].receive('control_access', JSON.stringify(snapshot))
    expect(received).toEqual([{ type: 'control_access', data: snapshot }])
  })
})

describe('ServerSentEventsClient handler isolation', () => {
  it('still tells the later handlers when an earlier handler throws, and reports the error', () => {
    const { client, eventSources, reportedErrors } = createClient()
    const received: unknown[] = []
    client.subscribe(() => {
      throw new Error('broken handler')
    })
    client.subscribe((payload) => received.push(payload))
    client.connect()
    eventSources[0].receive('temps', JSON.stringify({ hotend_actual: 1 }))
    expect(received).toHaveLength(1)
    expect(reportedErrors).toHaveLength(1)
  })

  it('still tells the later status handlers when an earlier one throws', () => {
    const { client, eventSources, reportedErrors } = createClient()
    const statuses: boolean[] = []
    client.connect()
    client.subscribeToStatus(() => {
      if (statuses.length > 0) throw new Error('broken status handler')
      statuses.push(false)
    })
    client.subscribeToStatus((status) => statuses.push(status.isConnected))
    eventSources[0].open()
    expect(statuses.at(-1)).toBe(true)
    expect(reportedErrors).toHaveLength(1)
  })

  it.each(['null', '"text"', '42'])('drops a message whose data is %s instead of an object', (text) => {
    const { client, eventSources } = createClient()
    const received: unknown[] = []
    client.subscribe((payload) => received.push(payload))
    client.connect()
    eventSources[0].receive('temps', text)
    expect(received).toHaveLength(0)
  })
})
