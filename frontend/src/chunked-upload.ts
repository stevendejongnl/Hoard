/** What a call needs to send a request, so a test can hand it a fake one. */
export type Send = (path: string, options?: RequestInit) => Promise<Response>

export interface Part {
  start: number
  end: number
}

export interface UploadResult {
  item: { path: string }
}

export interface PartsUploadOptions {
  /** the size of one part, in bytes */
  chunkBytes: number
  send?: Send
  /** makes the id that ties the parts of one upload together */
  makeUploadId?: () => string
  /** called after each part with the share of the file that has been sent, from 0 to 1 */
  onProgress?: (share: number) => void
  /** waits before a part is tried again */
  wait?: (milliseconds: number) => Promise<void>
}

const UPLOAD_PATH = '/api/files/chunks/upload'
const CANCEL_PATH = '/api/files/chunks/cancel'
const TRIES_AFTER_THE_FIRST = 2
const WAIT_BEFORE_A_NEW_TRY_MILLISECONDS = 1000
const PART_TIMEOUT_MILLISECONDS = 5 * 60 * 1000
const UPLOAD_ID_BYTES = 16

/** Where each part of a file of this size starts and ends. */
export function planParts(size: number, chunkBytes: number): Part[] {
  const parts: Part[] = []
  for (let start = 0; start < size; start += chunkBytes) parts.push({ start, end: Math.min(start + chunkBytes, size) })
  return parts
}

/** An id of 32 hexadecimal characters; it works where `crypto.randomUUID` does not, as on a plain http address. */
export function makeRandomUploadId(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(UPLOAD_ID_BYTES))
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('')
}

function waitFor(milliseconds: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, milliseconds))
}

interface PartRequest {
  uploadId: string
  file: File
  part: Part
  index: number
  total: number
}

function buildPartBody(request: PartRequest): FormData {
  const body = new FormData()
  body.append('upload_id', request.uploadId)
  body.append('filename', request.file.name)
  body.append('chunk_index', String(request.index))
  body.append('total_chunks', String(request.total))
  body.append('file', request.file.slice(request.part.start, request.part.end), 'part')
  return body
}

async function readServerMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown }
    return typeof body.detail === 'string' ? body.detail : ''
  } catch {
    return ''
  }
}

async function describeFailedPart(request: PartRequest, response: Response): Promise<string> {
  const message = await readServerMessage(response)
  const reason = message ? `${response.status} ${message}` : `${response.status}`
  return `Part ${request.index + 1} of ${request.total} failed: ${reason}`
}

async function sendPartOnce(request: PartRequest, send: Send): Promise<unknown> {
  const response = await send(UPLOAD_PATH, {
    method: 'POST',
    body: buildPartBody(request),
    signal: AbortSignal.timeout(PART_TIMEOUT_MILLISECONDS),
  })
  if (!response.ok) throw new Error(await describeFailedPart(request, response))
  return response.json()
}

async function sendPart(request: PartRequest, options: Required<Pick<PartsUploadOptions, 'send' | 'wait'>>) {
  let failure: unknown
  for (let attempt = 0; attempt <= TRIES_AFTER_THE_FIRST; attempt += 1) {
    if (attempt > 0) await options.wait(WAIT_BEFORE_A_NEW_TRY_MILLISECONDS)
    try {
      return await sendPartOnce(request, options.send)
    } catch (caught) {
      failure = caught
    }
  }
  throw failure
}

async function cancelUpload(uploadId: string, send: Send): Promise<void> {
  try {
    await send(`${CANCEL_PATH}/${uploadId}`, { method: 'DELETE' })
  } catch {
    // the server removes an upload that nobody finishes; the failure to cancel must not hide the real one
  }
}

function readFinishedAnswer(answer: unknown): UploadResult {
  const finished = answer as { status?: string; result?: UploadResult }
  if (finished.status !== 'complete' || !finished.result) throw new Error('The server did not finish the upload')
  return finished.result
}

/** Send a file in parts of `chunkBytes`, in order; a part that fails is tried twice more, and a failure cancels the upload. */
export async function uploadInParts(file: File, options: PartsUploadOptions): Promise<UploadResult> {
  const send = options.send ?? fetch
  const wait = options.wait ?? waitFor
  const uploadId = (options.makeUploadId ?? makeRandomUploadId)()
  const parts = planParts(file.size, options.chunkBytes)
  let answer: unknown
  try {
    for (const [index, part] of parts.entries()) {
      answer = await sendPart({ uploadId, file, part, index, total: parts.length }, { send, wait })
      options.onProgress?.(part.end / file.size)
    }
    return readFinishedAnswer(answer)
  } catch (failure) {
    await cancelUpload(uploadId, send)
    throw failure
  }
}
