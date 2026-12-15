export type Route =
  | '/'
  | '/history'
  | '/spools'
  | '/control'
  | '/system'
  | '/detections'
  | '/projects'
  | `/projects/${string}`
  | `/prints/${string}`

/** What the router needs from the browser, so a test can hand it a fake one. */
export interface RouterEnvironment {
  readPathname(): string
  pushPath(path: string): void
  /** returns the function that stops listening */
  listenToHistoryChanges(listener: () => void): () => void
}

const PROJECT_PREFIX = '/projects/'
const PRINT_PREFIX = '/prints/'

export const browserEnvironment: RouterEnvironment = {
  readPathname: () => window.location.pathname,
  pushPath: (path) => window.history.pushState({}, '', path),
  listenToHistoryChanges: (listener) => {
    window.addEventListener('popstate', listener)
    return () => window.removeEventListener('popstate', listener)
  },
}

function decodeJobId(encoded: string): string | null {
  try {
    return decodeURIComponent(encoded) || null
  } catch {
    return null
  }
}

export class Router {
  private listeners: Array<(route: Route) => void> = []

  constructor(private readonly environment: RouterEnvironment) {}

  get current(): Route {
    const pathname = this.environment.readPathname()
    if (pathname === '/history') return '/history'
    if (pathname === '/spools') return '/spools'
    if (pathname === '/control') return '/control'
    if (pathname === '/system') return '/system'
    if (pathname === '/detections') return '/detections'
    if (pathname === '/projects') return '/projects'
    if (pathname.startsWith(PROJECT_PREFIX)) return pathname as `/projects/${string}`
    if (pathname.startsWith(PRINT_PREFIX)) return pathname as `/prints/${string}`
    return '/'
  }

  get projectId(): number | null {
    const pathname = this.environment.readPathname()
    if (!pathname.startsWith(PROJECT_PREFIX)) return null
    const segment = pathname.split('/')[2]
    return /^\d+$/.test(segment) ? parseInt(segment, 10) : null
  }

  get printJobId(): string | null {
    const pathname = this.environment.readPathname()
    if (!pathname.startsWith(PRINT_PREFIX)) return null
    return decodeJobId(pathname.slice(PRINT_PREFIX.length))
  }

  navigate(path: Route): void {
    this.environment.pushPath(path)
    this.listeners.forEach((listener) => listener(this.current))
  }

  listen(listener: (route: Route) => void): () => void {
    this.listeners.push(listener)
    const stopListeningToHistory = this.environment.listenToHistoryChanges(() => listener(this.current))
    return () => {
      this.listeners = this.listeners.filter((registered) => registered !== listener)
      stopListeningToHistory()
    }
  }
}

export function createRouter(environment: RouterEnvironment = browserEnvironment): Router {
  return new Router(environment)
}

export const router = createRouter()

declare global {
  interface Window {
    router: Router
  }
}
window.router = router
