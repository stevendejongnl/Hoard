/**
 * Zooming into the camera picture. Positions are fractions of the size of the view, measured from its middle, so a
 * zoomed picture stays the same when the view changes size.
 */
export interface Zoom {
  scale: number
  x: number
  y: number
}

export interface ZoomPoint {
  x: number
  y: number
}

export const NO_ZOOM: Zoom = { scale: 1, x: 0, y: 0 }
const MAXIMUM_SCALE = 8
const WHEEL_SPEED = 0.0015
/** a trackpad pinch arrives as a wheel with ctrl, in much smaller steps */
const PINCH_WHEEL_SPEED = 0.01
const PIXELS_PER_WHEEL_LINE = 16

function clamp(value: number, limit: number): number {
  return Math.max(-limit, Math.min(limit, value)) || 0
}

/** The picture never leaves a gap at an edge of the view. */
function keepInView({ scale, x, y }: Zoom): Zoom {
  const limit = (scale - 1) / 2
  return { scale, x: clamp(x, limit), y: clamp(y, limit) }
}

export function zoomAround(zoom: Zoom, factor: number, point: ZoomPoint): Zoom {
  const scale = Math.max(1, Math.min(MAXIMUM_SCALE, zoom.scale * factor))
  const ratio = scale / zoom.scale
  return keepInView({ scale, x: point.x - (point.x - zoom.x) * ratio, y: point.y - (point.y - zoom.y) * ratio })
}

export function panZoom(zoom: Zoom, x: number, y: number): Zoom {
  return keepInView({ scale: zoom.scale, x: zoom.x + x, y: zoom.y + y })
}

export function factorForWheel(wheel: Pick<WheelEvent, 'deltaY' | 'deltaMode' | 'ctrlKey'>): number {
  const pixels = wheel.deltaMode === 1 ? wheel.deltaY * PIXELS_PER_WHEEL_LINE : wheel.deltaY
  return Math.exp(-pixels * (wheel.ctrlKey ? PINCH_WHEEL_SPEED : WHEEL_SPEED))
}

export function describeZoom(zoom: Zoom): string {
  return `${zoom.scale.toFixed(1)}×`
}

function measureDistance(first: ZoomPoint, second: ZoomPoint): number {
  return Math.hypot(first.x - second.x, first.y - second.y)
}

function findMiddle(first: ZoomPoint, second: ZoomPoint): ZoomPoint {
  return { x: (first.x + second.x) / 2, y: (first.y + second.y) / 2 }
}

/** The fingers or the mouse button on the picture: one drags it, two zoom it. */
export class ZoomGesture {
  private readonly pointers = new Map<number, ZoomPoint>()

  press(pointer: number, point: ZoomPoint): void {
    this.pointers.set(pointer, point)
  }

  release(pointer: number): void {
    this.pointers.delete(pointer)
  }

  move(pointer: number, point: ZoomPoint, zoom: Zoom): Zoom {
    const previous = this.pointers.get(pointer)
    if (!previous) return zoom
    this.pointers.set(pointer, point)
    const other = [...this.pointers].find(([id]) => id !== pointer)?.[1]
    if (!other) return panZoom(zoom, point.x - previous.x, point.y - previous.y)
    const before = findMiddle(previous, other)
    const after = findMiddle(point, other)
    const factor = measureDistance(point, other) / (measureDistance(previous, other) || 1)
    return panZoom(zoomAround(zoom, factor, before), after.x - before.x, after.y - before.y)
  }
}
