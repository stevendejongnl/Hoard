import { HttpError } from './api'

/** What push needs from the browser and the server, so a test can hand it fakes. */
export interface PushEnvironment {
  supportsPush(): boolean
  supportsServiceWorker(): boolean
  requestPermission(): Promise<NotificationPermission>
  readRegistration(): Promise<ServiceWorkerRegistration>
  requestJson(url: string, requestOptions?: RequestInit): Promise<{ key?: string }>
  registerWorker(path: string): Promise<unknown>
}

const VAPID_KEY_URL = '/api/push/vapid-public-key'
const JSON_HEADERS = { 'Content-Type': 'application/json' }

function urlBase64ToUint8Array(base64String: string): Uint8Array {
  const padding = '='.repeat((4 - (base64String.length % 4)) % 4)
  const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/')
  const rawData = atob(base64)
  const outputArray = new Uint8Array(rawData.length)
  for (let index = 0; index < rawData.length; index++) {
    outputArray[index] = rawData.charCodeAt(index)
  }
  return outputArray
}

function postJson(environment: PushEnvironment, url: string, body: unknown): Promise<unknown> {
  return environment.requestJson(url, { method: 'POST', headers: JSON_HEADERS, body: JSON.stringify(body) })
}

type Send = (url: string, requestOptions?: RequestInit) => Promise<Response>

export function requestJsonFromServer(
  url: string,
  requestOptions?: RequestInit,
  send: Send = fetch,
): Promise<{ key?: string }> {
  return send(url, requestOptions).then(readJsonOrFail)
}

async function readJsonOrFail(reply: Response): Promise<{ key?: string }> {
  if (!reply.ok) throw new HttpError(reply.status, reply.statusText)
  return reply.json()
}

export const browserPushEnvironment: PushEnvironment = {
  supportsPush: () => 'serviceWorker' in navigator && 'PushManager' in window,
  supportsServiceWorker: () => 'serviceWorker' in navigator,
  requestPermission: () => Notification.requestPermission(),
  readRegistration: () => navigator.serviceWorker.ready,
  requestJson: (url, requestOptions) => requestJsonFromServer(url, requestOptions),
  registerWorker: (path) => navigator.serviceWorker.register(path),
}

export class PushClient {
  constructor(private readonly environment: PushEnvironment) {}

  isSupported(): boolean {
    return this.environment.supportsPush()
  }

  async isConfigured(): Promise<boolean> {
    return Boolean((await this.environment.requestJson(VAPID_KEY_URL)).key)
  }

  async loadSubscription(): Promise<PushSubscription | null> {
    if (!this.environment.supportsPush()) return null
    const registration = await this.environment.readRegistration()
    return registration.pushManager.getSubscription()
  }

  async subscribe(): Promise<void> {
    const permission = await this.environment.requestPermission()
    if (permission !== 'granted') throw new Error('permission denied')
    const keyResponse = await this.environment.requestJson(VAPID_KEY_URL)
    if (!keyResponse.key) throw new Error('push is not configured on the server')
    const registration = await this.environment.readRegistration()
    const subscription = await registration.pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: urlBase64ToUint8Array(keyResponse.key) as BufferSource,
    })
    await this.sendSubscription(subscription)
  }

  /** The browser keeps no subscription that the server does not know. */
  private async sendSubscription(subscription: PushSubscription): Promise<void> {
    const json = subscription.toJSON()
    try {
      await postJson(this.environment, '/api/push/subscribe', { endpoint: json.endpoint, keys: json.keys })
    } catch (error) {
      await subscription.unsubscribe()
      throw error
    }
  }

  async unsubscribe(): Promise<void> {
    const subscription = await this.loadSubscription()
    if (!subscription) return
    await postJson(this.environment, '/api/push/unsubscribe', { endpoint: subscription.endpoint })
    await subscription.unsubscribe()
  }

  registerServiceWorker(): void {
    if (!this.environment.supportsServiceWorker()) return
    this.environment.registerWorker('/sw.js').catch(() => {})
  }
}

export function createPushClient(environment: PushEnvironment = browserPushEnvironment): PushClient {
  return new PushClient(environment)
}

const browserPushClient = createPushClient()

export const pushSupported = (): boolean => browserPushClient.isSupported()
export const isPushConfigured = (): Promise<boolean> => browserPushClient.isConfigured()
export const getPushSubscription = (): Promise<PushSubscription | null> => browserPushClient.loadSubscription()
export const subscribeToPush = (): Promise<void> => browserPushClient.subscribe()
export const unsubscribeFromPush = (): Promise<void> => browserPushClient.unsubscribe()
export const registerServiceWorker = (): void => browserPushClient.registerServiceWorker()
