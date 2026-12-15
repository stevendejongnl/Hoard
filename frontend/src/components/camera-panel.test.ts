import { afterEach, describe, expect, it } from 'vitest'
import type { Webcam } from '../api'
import type { FrameSample } from '../camera-stream-watchdog'
import './camera-panel'
import { downloadSnapshot } from './camera-panel'
import type { CameraPanel } from './camera-panel'

function createWebcam(overrides: Partial<Webcam> = {}): Webcam {
  return {
    name: 'Enclosure',
    stream_url: '/api/webcams/0/stream',
    snapshot_url: '/api/webcams/0/snapshot',
    aspect_ratio: '4:3',
    target_fps: 15,
    ...overrides,
  } as Webcam
}

interface Calls {
  snapshots: string[]
  fullscreens: HTMLElement[]
}

async function createPanel(
  calls: Calls,
  webcams: Webcam[] = [createWebcam()],
  properties: Partial<CameraPanel> = {},
): Promise<CameraPanel> {
  const panel = document.createElement('camera-panel') as CameraPanel
  panel.loadWebcams = async () => webcams
  panel.saveSnapshot = async (webcam) => void calls.snapshots.push(webcam.name)
  panel.openFullscreen = (element) => void calls.fullscreens.push(element)
  Object.assign(panel, properties)
  document.body.appendChild(panel)
  await new Promise((resolve) => setTimeout(resolve, 0))
  await panel.updateComplete
  return panel
}

function createCalls(): Calls {
  return { snapshots: [], fullscreens: [] }
}

afterEach(() => {
  document.body.replaceChildren()
})

describe('camera panel', () => {
  it('names the camera with its aspect ratio and frame rate', async () => {
    const panel = await createPanel(createCalls())
    expect(panel.querySelector('.camera-overlay')?.textContent?.replace(/\s+/g, ' ').trim()).toBe(
      'Enclosure 4:3 · 15 fps',
    )
    expect(panel.querySelector('.camera-heading')?.textContent?.replace(/\s+/g, ' ').trim()).toBe('Enclosure 15 fps')
  })

  it('shows the stream of the camera', async () => {
    const panel = await createPanel(createCalls())
    expect(panel.querySelector('img.camera-stream')?.getAttribute('src')).toBe('/api/webcams/0/stream')
  })

  it('says the stream is not available when it cannot be loaded', async () => {
    const panel = await createPanel(createCalls())
    panel.querySelector('img.camera-stream')?.dispatchEvent(new Event('error'))
    await panel.updateComplete
    expect(panel.querySelector('img.camera-stream')).toBeNull()
    expect(panel.querySelector('.camera-unavailable')?.textContent).toBe('[Live camera stream]')
  })

  it('says the same without any camera', async () => {
    const panel = await createPanel(createCalls(), [])
    expect(panel.querySelector('.camera-unavailable')?.textContent).toBe('[Live camera stream]')
    expect(panel.querySelector('.camera-overlay')).toBeNull()
  })

  it('switches to the next camera and around again', async () => {
    const panel = await createPanel(createCalls(), [
      createWebcam(),
      createWebcam({ name: 'Toolhead', stream_url: '/two' }),
    ])
    panel.querySelector<HTMLElement>('button[aria-label="Switch camera"]')?.click()
    await panel.updateComplete
    expect(panel.querySelector('.camera-overlay')?.textContent).toContain('Toolhead')
    panel.querySelector<HTMLElement>('button[aria-label="Switch camera"]')?.click()
    await panel.updateComplete
    expect(panel.querySelector('.camera-overlay')?.textContent).toContain('Enclosure')
  })

  it('saves a snapshot of the camera that is shown', async () => {
    const calls = createCalls()
    const panel = await createPanel(calls)
    panel.querySelector<HTMLElement>('button[aria-label="Save snapshot"]')?.click()
    expect(calls.snapshots).toEqual(['Enclosure'])
  })

  it('opens the viewport fullscreen', async () => {
    const calls = createCalls()
    const panel = await createPanel(calls)
    panel.querySelector<HTMLElement>('button[aria-label="Open camera fullscreen"]')?.click()
    expect(calls.fullscreens).toEqual([panel.querySelector('.camera-viewport')])
  })
})

class FakeCameraEnvironment {
  time = 0
  nextFrame: FrameSample | null = null
  captures: { image: HTMLImageElement; canvas: HTMLCanvasElement }[] = []
  tickers: (() => void)[] = []
  stoppedTickers = 0
  retries: { callback: () => void; delay: number; isCancelled: boolean }[] = []

  now = () => this.time

  captureFrame = (image: HTMLImageElement, canvas: HTMLCanvasElement) => {
    this.captures.push({ image, canvas })
    return this.nextFrame
  }

  startTicking = (callback: () => void) => {
    this.tickers.push(callback)
    return () => void this.stoppedTickers++
  }

  waitBeforeRetry = (callback: () => void, delay: number) => {
    const retry = { callback, delay, isCancelled: false }
    this.retries.push(retry)
    return () => void (retry.isCancelled = true)
  }

  async tick(panel: CameraPanel, frame: FrameSample | null, elapsed = 500): Promise<void> {
    this.time += elapsed
    this.nextFrame = frame
    this.tickers.forEach((callback) => callback())
    await panel.updateComplete
  }
}

function createFrame(signature: string, isBlank = false): FrameSample {
  return { signature, isBlank }
}

async function createWatchedPanel(environment: FakeCameraEnvironment, webcams?: Webcam[]): Promise<CameraPanel> {
  return createPanel(createCalls(), webcams, {
    now: environment.now,
    captureFrame: environment.captureFrame,
    startTicking: environment.startTicking,
    waitBeforeRetry: environment.waitBeforeRetry,
  })
}

function findLastFrame(panel: CameraPanel): HTMLCanvasElement {
  return panel.querySelector<HTMLCanvasElement>('canvas.camera-last-frame')!
}

function findStreamAddress(panel: CameraPanel): string | null | undefined {
  return panel.querySelector('img.camera-stream')?.getAttribute('src')
}

async function failStream(panel: CameraPanel): Promise<void> {
  panel.querySelector('img.camera-stream')?.dispatchEvent(new Event('error'))
  await panel.updateComplete
}

async function runLatestRetry(panel: CameraPanel, environment: FakeCameraEnvironment): Promise<void> {
  environment.retries[environment.retries.length - 1].callback()
  await panel.updateComplete
}

describe('the last frame of the camera', () => {
  it('has a canvas for it, hidden until a frame was captured', async () => {
    const panel = await createWatchedPanel(new FakeCameraEnvironment())
    expect(findLastFrame(panel).hidden).toBe(true)
  })

  it('captures the frame of the stream into that canvas on every tick', async () => {
    const environment = new FakeCameraEnvironment()
    const panel = await createWatchedPanel(environment)
    await environment.tick(panel, createFrame('a'))
    expect(environment.captures).toEqual([
      { image: panel.querySelector('img.camera-stream'), canvas: findLastFrame(panel) },
    ])
  })

  it('keeps the canvas hidden while the frames keep changing', async () => {
    const environment = new FakeCameraEnvironment()
    const panel = await createWatchedPanel(environment)
    await environment.tick(panel, createFrame('a'), 1000)
    await environment.tick(panel, createFrame('b'), 1000)
    await environment.tick(panel, createFrame('c'), 1000)
    expect(findLastFrame(panel).hidden).toBe(true)
  })

  it('shows the last frame when the frames stop changing', async () => {
    const environment = new FakeCameraEnvironment()
    const panel = await createWatchedPanel(environment)
    await environment.tick(panel, createFrame('a'), 0)
    await environment.tick(panel, createFrame('a'), 2000)
    expect(findLastFrame(panel).hidden).toBe(false)
  })

  it('shows the last frame when the stream goes blank', async () => {
    const environment = new FakeCameraEnvironment()
    const panel = await createWatchedPanel(environment)
    await environment.tick(panel, createFrame('a'), 0)
    await environment.tick(panel, createFrame('black', true), 2000)
    expect(findLastFrame(panel).hidden).toBe(false)
  })

  it('shows nothing extra when no frame was ever captured', async () => {
    const environment = new FakeCameraEnvironment()
    const panel = await createWatchedPanel(environment)
    await environment.tick(panel, null, 5000)
    expect(findLastFrame(panel).hidden).toBe(true)
  })

  it('hides the last frame again when a new frame arrives', async () => {
    const environment = new FakeCameraEnvironment()
    const panel = await createWatchedPanel(environment)
    await environment.tick(panel, createFrame('a'), 0)
    await environment.tick(panel, createFrame('a'), 2000)
    await environment.tick(panel, createFrame('b'), 500)
    expect(findLastFrame(panel).hidden).toBe(true)
  })

  it('forgets the last frame of a camera when it switches to the next camera', async () => {
    const environment = new FakeCameraEnvironment()
    const panel = await createWatchedPanel(environment, [
      createWebcam(),
      createWebcam({ name: 'Toolhead', stream_url: '/two' }),
    ])
    await environment.tick(panel, createFrame('a'), 0)
    await environment.tick(panel, createFrame('a'), 2000)
    panel.querySelector<HTMLElement>('button[aria-label="Switch camera"]')?.click()
    await panel.updateComplete
    expect(findLastFrame(panel).hidden).toBe(true)
  })
})

describe('the camera going back to live', () => {
  it('loads the stream again when the frames stay the same for a long time', async () => {
    const environment = new FakeCameraEnvironment()
    const panel = await createWatchedPanel(environment)
    await environment.tick(panel, createFrame('a'), 0)
    await environment.tick(panel, createFrame('a'), 8000)
    expect(findStreamAddress(panel)).toBe('/api/webcams/0/stream?reconnect=1')
  })

  it('keeps showing the last frame while the stream loads again, until a new frame arrives', async () => {
    const environment = new FakeCameraEnvironment()
    const panel = await createWatchedPanel(environment)
    await environment.tick(panel, createFrame('a'), 0)
    await environment.tick(panel, createFrame('a'), 8000)
    await environment.tick(panel, null, 500)
    expect(findLastFrame(panel).hidden).toBe(false)
    await environment.tick(panel, createFrame('b'), 500)
    expect(findLastFrame(panel).hidden).toBe(true)
  })

  it('shows the last frame instead of the text when the stream fails, and loads it again after a second', async () => {
    const environment = new FakeCameraEnvironment()
    const panel = await createWatchedPanel(environment)
    await environment.tick(panel, createFrame('a'), 0)
    await failStream(panel)
    expect(findLastFrame(panel).hidden).toBe(false)
    expect(panel.querySelector('.camera-unavailable')).toBeNull()
    expect(environment.retries.map((retry) => retry.delay)).toEqual([1000])
    await runLatestRetry(panel, environment)
    expect(findStreamAddress(panel)).toBe('/api/webcams/0/stream?reconnect=1')
  })

  it('waits longer after every failure', async () => {
    const environment = new FakeCameraEnvironment()
    const panel = await createWatchedPanel(environment)
    await failStream(panel)
    await runLatestRetry(panel, environment)
    await failStream(panel)
    await runLatestRetry(panel, environment)
    await failStream(panel)
    expect(environment.retries.map((retry) => retry.delay)).toEqual([1000, 2000, 4000])
  })

  it('starts again from one second after the stream delivered a frame', async () => {
    const environment = new FakeCameraEnvironment()
    const panel = await createWatchedPanel(environment)
    await failStream(panel)
    await runLatestRetry(panel, environment)
    await environment.tick(panel, createFrame('a'))
    await failStream(panel)
    expect(environment.retries.map((retry) => retry.delay)).toEqual([1000, 1000])
  })

  it('still says the stream is not available when it fails before any frame', async () => {
    const environment = new FakeCameraEnvironment()
    const panel = await createWatchedPanel(environment)
    await failStream(panel)
    expect(panel.querySelector('.camera-unavailable')?.textContent).toBe('[Live camera stream]')
  })

  it('loads the stream again at once when the page becomes visible again', async () => {
    const panel = await createWatchedPanel(new FakeCameraEnvironment())
    document.dispatchEvent(new Event('visibilitychange'))
    await panel.updateComplete
    expect(findStreamAddress(panel)).toBe('/api/webcams/0/stream?reconnect=1')
  })

  it('does nothing when the page becomes hidden', async () => {
    const panel = await createWatchedPanel(new FakeCameraEnvironment())
    Object.defineProperty(document, 'visibilityState', { value: 'hidden', configurable: true })
    document.dispatchEvent(new Event('visibilitychange'))
    delete (document as { visibilityState?: string }).visibilityState
    await panel.updateComplete
    expect(findStreamAddress(panel)).toBe('/api/webcams/0/stream')
  })

  it('stops watching and retrying when it is removed', async () => {
    const environment = new FakeCameraEnvironment()
    const panel = await createWatchedPanel(environment)
    await failStream(panel)
    panel.remove()
    expect(environment.stoppedTickers).toBe(1)
    expect(environment.retries.map((retry) => retry.isCancelled)).toEqual([true])
  })
})

describe('measured frame rate', () => {
  const readHeading = (panel: CameraPanel) =>
    panel.querySelector('.camera-heading')?.textContent?.replace(/\s+/g, ' ').trim()

  it('shows the measured rate with the target as secondary text', async () => {
    const panel = await createPanel(createCalls(), [createWebcam({ measured_fps: 13.2 })])
    expect(readHeading(panel)).toBe('Enclosure 13.2 fps · target 15')
    expect(panel.querySelector('.camera-overlay')?.textContent?.replace(/\s+/g, ' ').trim()).toBe(
      'Enclosure 4:3 · 13.2 fps · target 15',
    )
  })

  it('marks a rate far below the target, and not one that is close to it', async () => {
    const slow = await createPanel(createCalls(), [createWebcam({ measured_fps: 8 })])
    expect(slow.querySelector('.camera-heading .camera-rate-low')).not.toBeNull()
    expect(slow.querySelector('.camera-rate-low')?.getAttribute('title')).toBe(
      'The camera sends fewer frames than its target',
    )
    document.body.replaceChildren()
    const close = await createPanel(createCalls(), [createWebcam({ measured_fps: 14 })])
    expect(close.querySelector('.camera-rate-low')).toBeNull()
  })

  it('shows the measured rate alone when the camera has no target', async () => {
    const withoutTarget = await createPanel(createCalls(), [createWebcam({ measured_fps: 12, target_fps: undefined })])
    expect(readHeading(withoutTarget)).toBe('Enclosure 12 fps')
  })

  it('reads the rate again every few seconds, and keeps the last one when that fails', async () => {
    let measured: number | null = 13
    let fails = false
    let refresh: () => void = () => undefined
    const panel = await createPanel(createCalls(), [], {
      loadWebcams: async () => {
        if (fails) throw new Error('offline')
        return [createWebcam({ measured_fps: measured })]
      },
      repeatEvery: (callback) => {
        refresh = callback
        return () => undefined
      },
    })
    expect(readHeading(panel)).toBe('Enclosure 13 fps · target 15')
    measured = 9
    refresh()
    await new Promise((resolve) => setTimeout(resolve, 0))
    await panel.updateComplete
    expect(readHeading(panel)).toBe('Enclosure 9 fps · target 15')
    fails = true
    refresh()
    await new Promise((resolve) => setTimeout(resolve, 0))
    await panel.updateComplete
    expect(readHeading(panel)).toBe('Enclosure 9 fps · target 15')
  })
})

describe('camera view', () => {
  class FakeStorage {
    readonly values = new Map<string, string>()
    getItem(key: string): string | null {
      return this.values.get(key) ?? null
    }
    setItem(key: string, value: string): void {
      this.values.set(key, value)
    }
  }

  const twoCameras = [createWebcam(), createWebcam({ name: 'Toolhead', stream_url: '/two' })]
  const labels = (panel: CameraPanel) =>
    Array.from(panel.querySelectorAll('.camera-buttons button')).map((button) => button.getAttribute('aria-label'))
  const click = async (panel: CameraPanel, selector: string) => {
    panel.querySelector<HTMLElement>(selector)?.click()
    await panel.updateComplete
  }
  const stream = (panel: CameraPanel) => panel.querySelector<HTMLImageElement>('img.camera-stream')!
  const viewport = (panel: CameraPanel) => panel.querySelector<HTMLElement>('.camera-viewport')!

  async function createViewPanel(webcams = [createWebcam()], storage = new FakeStorage()) {
    return createPanel(createCalls(), webcams, { viewStorage: storage })
  }

  it('has the fullscreen, snapshot and view buttons, and a switch button only with more than one camera', async () => {
    expect(labels(await createViewPanel())).toEqual(['Open camera fullscreen', 'Save snapshot', 'Camera view'])
    document.body.replaceChildren()
    expect(labels(await createViewPanel(twoCameras))).toEqual([
      'Open camera fullscreen',
      'Save snapshot',
      'Switch camera',
      'Camera view',
    ])
  })

  it('opens a menu with fit, fill and stretch, and closes it with Escape or the view button', async () => {
    const panel = await createViewPanel()
    expect(panel.querySelector('.camera-view-menu')).toBeNull()
    await click(panel, 'button[aria-label="Camera view"]')
    expect(panel.querySelector('.camera-view-menu')).not.toBeNull()
    expect(panel.querySelector('button[aria-label="Camera view"]')?.getAttribute('aria-expanded')).toBe('true')
    expect(panel.querySelector('button[data-fit="fit"]')?.getAttribute('aria-pressed')).toBe('true')
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await panel.updateComplete
    expect(panel.querySelector('.camera-view-menu')).toBeNull()
    await click(panel, 'button[aria-label="Camera view"]')
    await click(panel, 'button[aria-label="Camera view"]')
    expect(panel.querySelector('.camera-view-menu')).toBeNull()
  })

  it('fills the section with fit, fill and stretch', async () => {
    const panel = await createViewPanel()
    expect(viewport(panel).dataset.fit).toBe('fit')
    expect(stream(panel).style.objectFit).toBe('contain')
    await click(panel, 'button[aria-label="Camera view"]')
    await click(panel, 'button[data-fit="fill"]')
    expect([viewport(panel).dataset.fit, stream(panel).style.objectFit]).toEqual(['fill', 'cover'])
    expect(panel.querySelector('button[data-fit="fill"]')?.getAttribute('aria-pressed')).toBe('true')
    await click(panel, 'button[data-fit="stretch"]')
    expect([viewport(panel).dataset.fit, stream(panel).style.objectFit]).toEqual(['stretch', 'fill'])
  })

  it('turns a quarter at a time on top of the rotation of the camera, and a quarter turn swaps the box', async () => {
    const panel = await createViewPanel([createWebcam({ rotation: 90 })])
    expect(viewport(panel).dataset.quarter).toBe('true')
    await click(panel, 'button[aria-label="Camera view"]')
    await click(panel, '[data-action="rotate"]')
    expect(stream(panel).style.transform).toContain('rotate(180deg)')
    expect(viewport(panel).dataset.quarter).toBeUndefined()
    await click(panel, '[data-action="rotate"]')
    expect(stream(panel).style.transform).toContain('rotate(270deg)')
    expect(viewport(panel).dataset.quarter).toBe('true')
  })

  it('flips the picture on each axis and back', async () => {
    const panel = await createViewPanel()
    await click(panel, 'button[aria-label="Camera view"]')
    await click(panel, '[data-action="flip-horizontal"]')
    expect(stream(panel).style.transform).toContain('scale(-1, 1)')
    expect(panel.querySelector('[data-action="flip-horizontal"]')?.getAttribute('aria-pressed')).toBe('true')
    await click(panel, '[data-action="flip-vertical"]')
    expect(stream(panel).style.transform).toContain('scale(-1, -1)')
    await click(panel, '[data-action="flip-horizontal"]')
    expect(stream(panel).style.transform).toContain('scale(1, -1)')
  })

  it('keeps the view in the browser for each camera, and shows it again on the next visit', async () => {
    const storage = new FakeStorage()
    const first = await createViewPanel(twoCameras, storage)
    await click(first, 'button[aria-label="Camera view"]')
    await click(first, 'button[data-fit="fill"]')
    await click(first, '[data-action="rotate"]')
    document.body.replaceChildren()
    const second = await createViewPanel(twoCameras, storage)
    expect([viewport(second).dataset.fit, stream(second).style.transform]).toEqual([
      'fill',
      expect.stringContaining('rotate(90deg)'),
    ])
    await click(second, 'button[aria-label="Switch camera"]')
    expect(viewport(second).dataset.fit).toBe('fit')
  })

  it('saves a snapshot with the same turns and flips as the picture', async () => {
    const saved: { name: string; rotation: number; flipHorizontal: boolean }[] = []
    const panel = await createPanel(createCalls(), [createWebcam({ rotation: 90 })], {
      viewStorage: new FakeStorage(),
      saveSnapshot: async (webcam, orientation) =>
        void saved.push({ name: webcam.name, ...orientation, flipVertical: undefined } as never),
    })
    await click(panel, 'button[aria-label="Camera view"]')
    await click(panel, '[data-action="flip-horizontal"]')
    await click(panel, 'button[aria-label="Save snapshot"]')
    expect(saved).toEqual([expect.objectContaining({ name: 'Enclosure', rotation: 90, flipHorizontal: true })])
  })
})

describe('the stream retry', () => {
  it('cancels the retry that is waiting when the stream fails again', async () => {
    const environment = new FakeCameraEnvironment()
    const panel = await createWatchedPanel(environment)
    const image = panel.querySelector('img.camera-stream')!
    image.dispatchEvent(new Event('error'))
    image.dispatchEvent(new Event('error'))
    await panel.updateComplete
    expect(environment.retries.map((retry) => retry.isCancelled)).toEqual([true, false])
  })
})

describe('the camera list after a refresh', () => {
  it('shows the first camera again when the active one is gone', async () => {
    let webcams = [createWebcam(), createWebcam({ name: 'Toolhead', stream_url: '/two' })]
    let refresh: () => void = () => undefined
    const panel = await createPanel(createCalls(), [], {
      loadWebcams: async () => webcams,
      repeatEvery: (callback) => {
        refresh = callback
        return () => undefined
      },
    })
    panel.querySelector<HTMLElement>('button[aria-label="Switch camera"]')?.click()
    await panel.updateComplete
    webcams = [createWebcam()]
    refresh()
    await new Promise((resolve) => setTimeout(resolve, 0))
    await panel.updateComplete
    expect(panel.querySelector('.camera-overlay')?.textContent).toContain('Enclosure')
  })
})

describe('downloading a snapshot', () => {
  const webcam = createWebcam()
  const orientation = { rotation: 0, flipHorizontal: false, flipVertical: false }

  it('refuses a failed answer without reading it as a picture', async () => {
    let bitmapsRead = 0
    const download = downloadSnapshot(
      webcam,
      orientation,
      async () => new Response('gone', { status: 503 }),
      async () => void bitmapsRead++ as never,
    )
    await expect(download).rejects.toThrow()
    expect(bitmapsRead).toBe(0)
  })

  it('closes the picture it read, also when it cannot be drawn', async () => {
    let closed = 0
    const bitmap = { width: 4, height: 3, close: () => void closed++ } as unknown as ImageBitmap
    const download = downloadSnapshot(
      webcam,
      orientation,
      async () => new Response('x', { status: 200 }),
      async () => bitmap,
    )
    await expect(download).rejects.toThrow()
    expect(closed).toBe(1)
  })
})
