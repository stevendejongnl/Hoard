import { afterEach, describe, expect, it } from 'vitest'
import type { Webcam } from '../api'
import './camera-panel'
import type { CameraPanel } from './camera-panel'

const webcams = [
  { name: 'Enclosure', stream_url: '/a', snapshot_url: '/a' },
  { name: 'Nozzle', stream_url: '/b', snapshot_url: '/b' },
] as Webcam[]

async function createPanel(): Promise<{ panel: CameraPanel; viewport: HTMLElement }> {
  const panel = document.createElement('camera-panel') as CameraPanel
  panel.loadWebcams = async () => webcams
  document.body.appendChild(panel)
  await new Promise((resolve) => setTimeout(resolve, 0))
  await panel.updateComplete
  const viewport = panel.querySelector<HTMLElement>('.camera-viewport') as HTMLElement
  viewport.getBoundingClientRect = () => ({ left: 0, top: 0, width: 400, height: 300 }) as DOMRect
  return { panel, viewport }
}

function readTransform(panel: CameraPanel): string {
  return panel.querySelector<HTMLElement>('.camera-zoom-layer')?.style.transform ?? ''
}

function wheel(target: Element, deltaY: number): WheelEvent {
  const event = new WheelEvent('wheel', { deltaY, clientX: 200, clientY: 150, bubbles: true, cancelable: true })
  target.dispatchEvent(event)
  return event
}

function point(target: Element, type: string, pointerId: number, clientX: number, clientY: number): void {
  const event = new MouseEvent(type, { clientX, clientY, bubbles: true })
  Object.defineProperty(event, 'pointerId', { value: pointerId })
  target.dispatchEvent(event)
}

afterEach(() => {
  document.body.replaceChildren()
})

describe('zooming the camera', () => {
  it('zooms with the wheel and offers the way back', async () => {
    const { panel, viewport } = await createPanel()
    expect(panel.querySelector('.camera-zoom-reset')).toBeNull()
    expect(wheel(viewport, -300).defaultPrevented).toBe(true)
    await panel.updateComplete
    expect(readTransform(panel)).toContain('scale(1.5')
    panel.querySelector<HTMLButtonElement>('.camera-zoom-reset')?.click()
    await panel.updateComplete
    expect(readTransform(panel)).toContain('scale(1)')
  })

  it('leaves the page scrolling when there is nothing to zoom out of', async () => {
    const { viewport } = await createPanel()
    expect(wheel(viewport, 300).defaultPrevented).toBe(false)
  })

  it('zooms with two fingers', async () => {
    const { panel, viewport } = await createPanel()
    point(viewport, 'pointerdown', 1, 160, 150)
    point(viewport, 'pointerdown', 2, 240, 150)
    point(viewport, 'pointermove', 1, 120, 150)
    point(viewport, 'pointermove', 2, 280, 150)
    await panel.updateComplete
    expect(readTransform(panel)).toMatch(/scale\((1\.9+\d*|2(\.0+\d*)?)\)/)
  })

  it('shows the whole picture again after a double click', async () => {
    const { panel, viewport } = await createPanel()
    wheel(viewport, -300)
    viewport.dispatchEvent(new MouseEvent('dblclick', { bubbles: true }))
    await panel.updateComplete
    expect(readTransform(panel)).toContain('scale(1)')
  })

  it('starts the next camera without zoom', async () => {
    const { panel, viewport } = await createPanel()
    wheel(viewport, -300)
    panel.querySelector<HTMLButtonElement>('[aria-label="Switch camera"]')?.click()
    await panel.updateComplete
    expect(readTransform(panel)).toContain('scale(1)')
  })

  it('keeps a pinch from pulling the page to refresh', async () => {
    const { viewport } = await createPanel()
    let reachedPage = 0
    document.body.addEventListener('touchstart', () => (reachedPage += 1))
    const event = new Event('touchstart', { bubbles: true })
    Object.defineProperty(event, 'touches', { value: [{}, {}] })
    viewport.dispatchEvent(event)
    expect(reachedPage).toBe(0)
  })
})
