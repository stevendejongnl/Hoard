import { describe, expect, it } from 'vitest'
import {
  deletePrintPhoto,
  deleteProject,
  deleteProjectFile,
  deleteProjectLink,
  fetchJson,
  getSpoolByTag,
  HttpError,
  unlinkProjectPrint,
  uploadFile,
} from './api'

type Send = (path: string, options?: RequestInit) => Promise<Response>

function answering(status: number, body: string | null = null): Send {
  return async () => new Response(body, { status, statusText: 'Answer' })
}

const FAILED = answering(500, '{"detail":"broken"}')

async function expectHttpError(attempt: Promise<unknown>, status: number): Promise<void> {
  const error = await attempt.then(
    () => null,
    (caught: unknown) => caught,
  )
  expect(error).toBeInstanceOf(HttpError)
  expect((error as HttpError).status).toBe(status)
}

describe('the delete calls', () => {
  it('fail with an HttpError when the server answers with an error status', async () => {
    await expectHttpError(deleteProject(1, FAILED), 500)
    await expectHttpError(deleteProjectFile(1, 2, FAILED), 500)
    await expectHttpError(deleteProjectLink(1, 2, false, FAILED), 500)
    await expectHttpError(unlinkProjectPrint(1, 'job', FAILED), 500)
    await expectHttpError(deletePrintPhoto('job', 3, FAILED), 500)
  })

  it('succeed on an empty answer', async () => {
    await expect(deleteProject(1, answering(204))).resolves.toBeUndefined()
  })
})

describe('looking up a spool by tag', () => {
  it('gives null when there is no such spool', async () => {
    await expect(getSpoolByTag('tag', answering(404))).resolves.toBeNull()
  })

  it('fails with an HttpError, so a 502 can say that the printer cannot be reached', async () => {
    await expectHttpError(getSpoolByTag('tag', answering(502)), 502)
  })
})

describe('reading json', () => {
  it('gives undefined for an empty answer', async () => {
    await expect(fetchJson('/api/x', undefined, answering(204))).resolves.toBeUndefined()
  })

  it('gives the body of an answer', async () => {
    await expect(fetchJson('/api/x', undefined, answering(200, '{"a":1}'))).resolves.toEqual({ a: 1 })
  })
})

describe('uploading a file', () => {
  const MEGABYTE = 1024 * 1024

  function createPrinterServer(chunkMegabytes: number | undefined = 1) {
    const paths: string[] = []
    const send: Send = async (path) => {
      paths.push(path)
      if (path === '/api/version') {
        return new Response(JSON.stringify({ version: 'x', upload_chunk_megabytes: chunkMegabytes }))
      }
      if (path === '/api/files/upload') return new Response('{"item":{"path":"small.gcode"}}', { status: 201 })
      return new Response('{"status":"complete","filename":"big.gcode","result":{"item":{"path":"big.gcode"}}}')
    }
    return { send, paths }
  }

  it('keeps one request for a file that is not bigger than one part', async () => {
    const { send, paths } = createPrinterServer()
    const result = await uploadFile(new File([new Uint8Array(MEGABYTE)], 'small.gcode'), { send })
    expect(result).toEqual({ item: { path: 'small.gcode' } })
    expect(paths).toEqual(['/api/version', '/api/files/upload'])
  })

  it('sends a file that is bigger than one part in parts, as many as the part size needs', async () => {
    const { send, paths } = createPrinterServer()
    const result = await uploadFile(new File([new Uint8Array(MEGABYTE * 2 + 1)], 'big.gcode'), {
      send,
      wait: async () => undefined,
    })
    expect(result).toEqual({ item: { path: 'big.gcode' } })
    expect(paths.filter((path) => path === '/api/files/chunks/upload')).toHaveLength(3)
    expect(paths).not.toContain('/api/files/upload')
  })

  it('uses one request when the server does not tell the part size', async () => {
    const { send, paths } = createPrinterServer(undefined)
    await uploadFile(new File([new Uint8Array(MEGABYTE * 2)], 'big.gcode'), { send })
    expect(paths).toEqual(['/api/version', '/api/files/upload'])
  })

  it('reports the progress of the parts', async () => {
    const { send } = createPrinterServer()
    const shares: number[] = []
    await uploadFile(new File([new Uint8Array(MEGABYTE * 2)], 'big.gcode'), {
      send,
      wait: async () => undefined,
      onProgress: (share) => shares.push(share),
    })
    expect(shares).toEqual([0.5, 1])
  })
})
