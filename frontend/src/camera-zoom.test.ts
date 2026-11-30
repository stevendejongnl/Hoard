import { describe, expect, it } from 'vitest'
import { NO_ZOOM, ZoomGesture, describeZoom, factorForWheel, panZoom, zoomAround } from './camera-zoom'

describe('zooming around a point', () => {
  it('keeps the point under the finger where it is', () => {
    expect(zoomAround(NO_ZOOM, 2, { x: 0.25, y: -0.1 })).toEqual({ scale: 2, x: -0.25, y: 0.1 })
  })

  it('stops at eight times', () => {
    expect(zoomAround(NO_ZOOM, 100, { x: 0, y: 0 }).scale).toBe(8)
  })

  it('never gets smaller than the whole picture, which sits in the middle again', () => {
    expect(zoomAround({ scale: 2, x: 0.5, y: 0.5 }, 0.1, { x: 0, y: 0 })).toEqual(NO_ZOOM)
  })
})

describe('moving a zoomed picture', () => {
  it('follows the move up to the edge of the picture', () => {
    expect(panZoom({ scale: 2, x: 0, y: 0 }, 0.2, -3)).toEqual({ scale: 2, x: 0.2, y: -0.5 })
  })

  it('does nothing without zoom', () => {
    expect(panZoom(NO_ZOOM, 0.2, 0.2)).toEqual(NO_ZOOM)
  })
})

describe('gesture', () => {
  it('zooms by how far two fingers move apart', () => {
    const gesture = new ZoomGesture()
    gesture.press(1, { x: -0.1, y: 0 })
    gesture.press(2, { x: 0.1, y: 0 })
    const zoom = gesture.move(2, { x: 0.2, y: 0 }, gesture.move(1, { x: -0.2, y: 0 }, NO_ZOOM))
    expect(zoom.scale).toBeCloseTo(2)
  })

  it('drags with one finger, and goes on with the other one after a pinch', () => {
    const gesture = new ZoomGesture()
    gesture.press(1, { x: 0, y: 0 })
    gesture.press(2, { x: 0.2, y: 0 })
    gesture.release(2)
    expect(gesture.move(1, { x: 0.1, y: 0 }, { scale: 2, x: 0, y: 0 })).toEqual({ scale: 2, x: 0.1, y: 0 })
  })

  it('ignores a pointer that is not pressed', () => {
    expect(new ZoomGesture().move(9, { x: 0.1, y: 0 }, { scale: 2, x: 0, y: 0 })).toEqual({ scale: 2, x: 0, y: 0 })
  })
})

describe('wheel', () => {
  it('zooms in when scrolling up and out when scrolling down', () => {
    expect(factorForWheel({ deltaY: -100, deltaMode: 0, ctrlKey: false })).toBeGreaterThan(1)
    expect(factorForWheel({ deltaY: 100, deltaMode: 0, ctrlKey: false })).toBeLessThan(1)
  })
})

describe('label', () => {
  it('shows the zoom with one decimal', () => {
    expect(describeZoom({ scale: 2.44, x: 0, y: 0 })).toBe('2.4×')
  })
})
