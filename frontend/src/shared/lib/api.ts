const API = '/api/v1'
const GUEST_KEY = 'medisa.guestCartToken'

export class ApiError extends Error {
  readonly status: number
  readonly data?: unknown
  constructor(status: number, message: string, data?: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.data = data
  }
}

let csrfToken: string | null = null

function apiErrorMessage(data: unknown): string {
  if (typeof data === 'object' && data !== null) {
    if ('detail' in data && typeof (data as { detail: unknown }).detail === 'string') return (data as { detail: string }).detail
    for (const value of Object.values(data)) {
      const message = Array.isArray(value) ? value.find((item) => typeof item === 'string') : typeof value === 'string' ? value : undefined
      if (message) return message as string
    }
  }
  return 'درخواست انجام نشد.'
}

export function getGuestToken() {
  return window.localStorage.getItem(GUEST_KEY)
}

async function guestToken() {
  let token = getGuestToken()
  if (!token) {
    const response = await fetch(`${API}/cart/guest/`, { method: 'POST', credentials: 'include', headers: await headers(true, false) })
    if (!response.ok) throw new ApiError(response.status, 'ساخت سبد مهمان انجام نشد.')
    const data = await response.json() as { guest_token: string }
    token = data.guest_token
    window.localStorage.setItem(GUEST_KEY, token)
  }
  return token
}

async function csrf() {
  const response = await fetch(`${API}/auth/csrf/`, { credentials: 'include', headers: { Accept: 'application/json' } })
  if (!response.ok) throw new ApiError(response.status, 'دریافت اعتبار امنیتی نشست انجام نشد.')
  const data = await response.json() as { csrfToken: string }
  csrfToken = data.csrfToken
  return csrfToken
}

async function headers(unsafe = false, withGuest = true) {
  const result: Record<string, string> = { Accept: 'application/json' }
  if (unsafe) {
    result['Content-Type'] = 'application/json'
    result['X-CSRFToken'] = csrfToken ?? await csrf()
  }
  if (withGuest) {
    const token = getGuestToken() ?? await guestToken()
    result['X-MEDISA-GUEST-CART'] = token
  }
  return result
}

export async function api<T>(path: string, options: { method?: string; body?: unknown; guest?: boolean; headers?: Record<string, string> } = {}): Promise<T> {
  const method = options.method ?? 'GET'
  const unsafe = !['GET', 'HEAD', 'OPTIONS'].includes(method)
  const requestHeaders = { ...await headers(unsafe, options.guest !== false), ...options.headers }
  const send = () => fetch(`${API}${path}`, { method, credentials: 'include', headers: requestHeaders, body: options.body === undefined ? undefined : JSON.stringify(options.body) })
  let response: Response
  try { response = await send() } catch { throw new ApiError(0, 'ارتباط با سرور برقرار نشد.') }
  if (response.status === 403 && unsafe) {
    csrfToken = null
    requestHeaders['X-CSRFToken'] = await csrf()
    response = await send()
  }
  const data: unknown = response.status === 204 ? undefined : await response.json().catch(() => undefined)
  if (!response.ok) {
    throw new ApiError(response.status, apiErrorMessage(data), data)
  }
  return data as T
}

export async function apiForm<T>(path: string, form: FormData, headersExtra: Record<string, string> = {}): Promise<T> {
  const requestHeaders: Record<string, string> = { Accept: 'application/json', 'X-CSRFToken': csrfToken ?? await csrf(), ...(getGuestToken() ? { 'X-MEDISA-GUEST-CART': getGuestToken() as string } : {}), ...headersExtra }
  const send = () => fetch(`${API}${path}`, { method: 'POST', credentials: 'include', headers: requestHeaders, body: form })
  let response: Response
  try { response = await send() } catch { throw new ApiError(0, 'ارتباط با سرور برقرار نشد.') }
  if (response.status === 403) { csrfToken = null; requestHeaders['X-CSRFToken'] = await csrf(); response = await send() }
  const data: unknown = await response.json().catch(() => undefined)
  if (!response.ok) {
    throw new ApiError(response.status, apiErrorMessage(data), data)
  }
  return data as T
}

export async function apiList<T>(path: string): Promise<T[]> {
  const items: T[] = []
  let next: string | null = path
  let pages = 0
  while (next && pages < 100) {
    const pageData: T[] | { results: T[]; next: string | null } = await api<T[] | { results: T[]; next: string | null }>(next, { guest: false })
    if (Array.isArray(pageData)) return pageData
    items.push(...pageData.results)
    if (pageData.next) {
      const nextUrl: URL = new URL(pageData.next, window.location.origin)
      next = `${nextUrl.pathname.replace(/^\/api\/v1/, "")}${nextUrl.search}`
    } else next = null
    pages += 1
  }
  return items
}

export function clearGuestToken() { window.localStorage.removeItem(GUEST_KEY) }
