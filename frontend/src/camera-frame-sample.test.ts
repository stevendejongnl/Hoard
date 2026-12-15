import { describe, expect, it } from 'vitest'
import { captureFrame, type FrameCanvas, type ProbeContext } from './camera-frame-sample'

const PIXEL_COUNT = 64 * 36

function createProbe(red: number, green = 0, blue = 0, failsToRead = false) {
  const drawn: number[][] = []
  const context: ProbeContext = {
    drawImage: (_image, ...area) => void drawn.push(area),
    getImageData: () => {
      if (failsToRead) throw new Error('tainted canvas')
      const data = new Uint8ClampedArray(PIXEL_COUNT * 4)
      for (let offset = 0; offset < data.length; offset += 4) data.set([red, green, blue, 255], offset)
      return { data } as ImageData
    },
  }
  return { context, drawn }
}

function createCanvas() {
  const drawn: unknown[] = []
  const canvas: FrameCanvas = {
    width: 0,
    height: 0,
    getContext: () => ({ drawImage: (image: unknown) => void drawn.push(image) }),
  }
  return { canvas, drawn }
}

function createImage(naturalWidth: number, naturalHeight = 480) {
  return { naturalWidth, naturalHeight } as HTMLImageElement
}

describe('captureFrame', () => {
  it('samples nothing while the stream has no picture yet', () => {
    const { context, drawn } = createProbe(200)
    expect(captureFrame(createImage(0), createCanvas().canvas, context)).toBeNull()
    expect(drawn).toEqual([])
  })

  it('describes a lit picture and keeps it in the canvas at its own size', () => {
    const { context } = createProbe(200, 100, 50)
    const { canvas, drawn } = createCanvas()
    const image = createImage(640, 480)
    const sample = captureFrame(image, canvas, context)
    expect(sample?.isBlank).toBe(false)
    expect([canvas.width, canvas.height]).toEqual([640, 480])
    expect(drawn).toEqual([image])
  })

  it('gives the same signature for the same picture and another for a different one', () => {
    const first = captureFrame(createImage(640), createCanvas().canvas, createProbe(200).context)
    const same = captureFrame(createImage(640), createCanvas().canvas, createProbe(200).context)
    const other = captureFrame(createImage(640), createCanvas().canvas, createProbe(90).context)
    expect(same?.signature).toBe(first?.signature)
    expect(other?.signature).not.toBe(first?.signature)
  })

  it('reports a black picture as blank and does not replace the last frame', () => {
    const { canvas, drawn } = createCanvas()
    const sample = captureFrame(createImage(640), canvas, createProbe(0, 0, 3).context)
    expect(sample?.isBlank).toBe(true)
    expect(drawn).toEqual([])
  })

  it('returns nothing when the picture cannot be read', () => {
    const { canvas, drawn } = createCanvas()
    expect(captureFrame(createImage(640), canvas, createProbe(200, 0, 0, true).context)).toBeNull()
    expect(drawn).toEqual([])
  })

  it('returns nothing when there is no probe context', () => {
    expect(captureFrame(createImage(640), createCanvas().canvas, null)).toBeNull()
  })
})
