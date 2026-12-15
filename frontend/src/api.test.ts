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
