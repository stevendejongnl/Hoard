import { describe, expect, it } from 'vitest'
import { planParts, uploadInParts } from './chunked-upload'

type Send = (path: string, options?: RequestInit) => Promise<Response>

interface Recorded {
  path: string
  method: string
  fields: Record<string, string>
  partText: string
}

async function readFormData(body: FormData): Promise<Pick<Recorded, 'fields' | 'partText'>> {
  const fields: Record<string, string> = {}
  let partText = ''
  for (const [name, value] of body.entries()) {
    if (typeof value === 'string') fields[name] = value
    else partText = await value.text()
  }
  return { fields, partText }
}

async function record(path: string, options: RequestInit = {}): Promise<Recorded> {
  const form = options.body instanceof FormData ? await readFormData(options.body) : { fields: {}, partText: '' }
  return { path, method: options.method ?? 'GET', ...form }
}

/** A server that answers every part, and the last one with the finished answer; `failures` says which sends fail. */
function createServer(totalParts: number, failures: number[] = [], cancelFails = false) {
  const recorded: Recorded[] = []
  const send: Send = async (path, options) => {
    const request = await record(path, options)
    recorded.push(request)
    if (request.method === 'DELETE') return new Response(null, { status: cancelFails ? 500 : 200 })
    if (failures.includes(recorded.length)) return new Response('{"detail":"broken"}', { status: 502 })
    const index = Number(request.fields.chunk_index)
    const body =
      index + 1 === totalParts
        ? { status: 'complete', filename: request.fields.filename, result: { item: { path: request.fields.filename } } }
        : { status: 'partial', received: index + 1, total: totalParts }
    return new Response(JSON.stringify(body), { status: 200 })
  }
  return { send, recorded }
}

const noWait = async () => undefined
const fixedId = () => 'upload-fixed-id'

function fileOf(text: string): File {
  return new File([text], 'big.gcode')
}

describe('planning the parts', () => {
  it('cuts a file into parts of the given size and a shorter last part', () => {
    expect(planParts(10, 4)).toEqual([
      { start: 0, end: 4 },
      { start: 4, end: 8 },
      { start: 8, end: 10 },
    ])
  })

  it('gives parts of equal size for a file that is a whole number of parts', () => {
    expect(planParts(8, 4)).toEqual([
      { start: 0, end: 4 },
      { start: 4, end: 8 },
    ])
  })

  it('gives one part for a file smaller than a part', () => {
    expect(planParts(3, 4)).toEqual([{ start: 0, end: 3 }])
  })
})

describe('uploading in parts', () => {
  it('sends the parts in order with the upload id, the file name, the index and the total', async () => {
    const { send, recorded } = createServer(3)
    await uploadInParts(fileOf('AAAABBBBCC'), { chunkBytes: 4, send, makeUploadId: fixedId, wait: noWait })
    expect(recorded.map((request) => request.path)).toEqual(Array(3).fill('/api/files/chunks/upload'))
    expect(recorded.map((request) => request.fields.chunk_index)).toEqual(['0', '1', '2'])
    expect(recorded.map((request) => request.partText)).toEqual(['AAAA', 'BBBB', 'CC'])
    expect(recorded[0].fields).toMatchObject({ upload_id: 'upload-fixed-id', filename: 'big.gcode', total_chunks: '3' })
  })

  it('gives the answer of the printer for the finished file', async () => {
    const { send } = createServer(2)
    const result = await uploadInParts(fileOf('AAAABB'), { chunkBytes: 4, send, makeUploadId: fixedId, wait: noWait })
    expect(result).toEqual({ item: { path: 'big.gcode' } })
  })

  it('reports the share that is sent after each part', async () => {
    const { send } = createServer(3)
    const shares: number[] = []
    await uploadInParts(fileOf('AAAABBBBCC'), {
      chunkBytes: 4,
      send,
      makeUploadId: fixedId,
      wait: noWait,
      onProgress: (share) => shares.push(share),
    })
    expect(shares).toEqual([0.4, 0.8, 1])
  })

  it('tries a part that fails again, twice at most, and then goes on', async () => {
    const { send, recorded } = createServer(2, [2, 3])
    await uploadInParts(fileOf('AAAABB'), { chunkBytes: 4, send, makeUploadId: fixedId, wait: noWait })
    expect(recorded.map((request) => request.fields.chunk_index)).toEqual(['0', '1', '1', '1'])
  })

  it('waits before each new try', async () => {
    const { send } = createServer(2, [2, 3])
    const waits: number[] = []
    await uploadInParts(fileOf('AAAABB'), {
      chunkBytes: 4,
      send,
      makeUploadId: fixedId,
      wait: async (milliseconds) => void waits.push(milliseconds),
    })
    expect(waits).toHaveLength(2)
  })

  it('gives up after the second new try, cancels the upload and sends nothing more', async () => {
    const { send, recorded } = createServer(3, [2, 3, 4])
    await expect(
      uploadInParts(fileOf('AAAABBBBCC'), { chunkBytes: 4, send, makeUploadId: fixedId, wait: noWait }),
    ).rejects.toThrow(/502/)
    const last = recorded[recorded.length - 1]
    expect([last.method, last.path]).toEqual(['DELETE', '/api/files/chunks/cancel/upload-fixed-id'])
    expect(recorded.filter((request) => request.method === 'POST')).toHaveLength(4)
  })

  it('shows the message of the server when a part fails', async () => {
    const { send } = createServer(2, [1, 2, 3])
    await expect(
      uploadInParts(fileOf('AAAABB'), { chunkBytes: 4, send, makeUploadId: fixedId, wait: noWait }),
    ).rejects.toThrow('Part 1 of 2 failed: 502 broken')
  })

  it('still names the status when the answer of a failed part has no message', async () => {
    const send = async (path: string) =>
      path.includes('cancel') ? new Response('{}') : new Response('gateway down', { status: 504 })
    await expect(
      uploadInParts(fileOf('AAAABB'), { chunkBytes: 4, send, makeUploadId: fixedId, wait: noWait }),
    ).rejects.toThrow('Part 1 of 2 failed: 504')
  })

  it('still reports the failure of the part when the cancel fails too', async () => {
    const { send } = createServer(2, [1, 2, 3], true)
    await expect(
      uploadInParts(fileOf('AAAABB'), { chunkBytes: 4, send, makeUploadId: fixedId, wait: noWait }),
    ).rejects.toThrow(/502/)
  })

  it('retries a part that fails because the network is gone', async () => {
    const answers: Array<() => Response> = [
      () => {
        throw new TypeError('network down')
      },
      () => new Response(JSON.stringify({ status: 'complete', result: { item: { path: 'big.gcode' } } })),
    ]
    const send: Send = async () => (answers.shift() as () => Response)()
    const result = await uploadInParts(fileOf('AAAA'), { chunkBytes: 8, send, makeUploadId: fixedId, wait: noWait })
    expect(result).toEqual({ item: { path: 'big.gcode' } })
  })

  it('makes an upload id that the server accepts when none is given', async () => {
    const { send, recorded } = createServer(2)
    await uploadInParts(fileOf('AAAABB'), { chunkBytes: 4, send, wait: noWait })
    expect(recorded[0].fields.upload_id).toMatch(/^[A-Za-z0-9_-]{8,64}$/)
    expect(recorded[1].fields.upload_id).toBe(recorded[0].fields.upload_id)
  })
})
