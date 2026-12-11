import type { AuthenticatedUser } from '@/features/auth/types'
import { api, ApiError } from '@/shared/lib/api'

export const adminFieldClass =
  'h-11 w-full rounded-sm border border-outline-variant bg-surface-white px-gutter-md text-body-md text-on-surface'
export const adminTextAreaClass =
  'min-h-24 w-full rounded-sm border border-outline-variant bg-surface-white p-gutter-md text-body-md text-on-surface'
export const adminTableCardClass = 'admin-card overflow-hidden !p-0'
export const adminThClass = 'px-4 py-3 font-medium'
export const adminTdClass = 'px-4 py-3 align-top'

export interface PageResponse<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export function pageQuery(page: number, params: Record<string, string | undefined>) {
  const search = new URLSearchParams({ page: String(page) })
  for (const [key, value] of Object.entries(params)) {
    if (value) search.set(key, value)
  }
  return search.toString()
}

export function fetchAdminPage<T>(path: string, query: string) {
  return api<PageResponse<T>>(`${path}?${query}`, { guest: false })
}

export function hasPermission(user: AuthenticatedUser | null | undefined, codename: string) {
  return Boolean(user?.permissions.includes(codename))
}

export function adminErrorMessage(error: unknown) {
  if (error instanceof ApiError) {
    if (error.status === 401) return 'نشست کاری شما معتبر نیست. دوباره وارد شوید.'
    if (error.status === 403) return 'دسترسی لازم برای این عملیات را ندارید.'
    return error.message
  }
  return 'ارتباط با سرور برقرار نشد. دوباره تلاش کنید.'
}

export function newIdempotencyKey() {
  return crypto.randomUUID()
}

const dateTimeFormatter = new Intl.DateTimeFormat('fa-IR', {
  dateStyle: 'medium',
  timeStyle: 'short',
  timeZone: 'Asia/Tehran',
})

export function formatDateTime(value: string | null | undefined) {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : dateTimeFormatter.format(date)
}

export function labelFor(labels: Record<string, string>, value: string | null | undefined) {
  if (!value) return '—'
  return labels[value] ?? value
}


export async function fetchAdminReceiptUrl(path: string) {
  const response = await fetch(`/api/v1${path}`, { credentials: 'include', headers: { Accept: '*/*' } })
  if (response.status === 401 || response.status === 403) {
    throw new ApiError(response.status, adminErrorMessage(new ApiError(response.status, '')))
  }
  if (!response.ok) throw new ApiError(response.status, 'دریافت رسید انجام نشد.')
  return URL.createObjectURL(await response.blob())
}
