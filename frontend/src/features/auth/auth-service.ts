import type {
  AuthenticatedUser,
  OtpRequestResponse,
  OtpVerifyResponse,
} from './types'

const AUTH_API_BASE = '/api/v1/auth'

let csrfToken: string | null = null

export interface AuthApiErrorOptions {
  status: number
  retryAfterSeconds?: number
  detail?: string
}

export class AuthApiError extends Error {
  readonly status: number
  readonly retryAfterSeconds?: number
  readonly detail?: string

  constructor(message: string, options: AuthApiErrorOptions) {
    super(message)
    this.name = 'AuthApiError'
    this.status = options.status
    this.retryAfterSeconds = options.retryAfterSeconds
    this.detail = options.detail
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function toNetworkError(): AuthApiError {
  return new AuthApiError('Network request failed.', { status: 0 })
}

async function parseErrorDetail(
  response: Response,
): Promise<string | undefined> {
  try {
    const data: unknown = await response.json()
    if (!isRecord(data)) return undefined
    if (typeof data.detail === 'string') return data.detail

    for (const value of Object.values(data)) {
      if (Array.isArray(value) && typeof value[0] === 'string') {
        return value[0]
      }
      if (typeof value === 'string') return value
    }
  } catch {
    return undefined
  }

  return undefined
}

async function toAuthApiError(response: Response): Promise<AuthApiError> {
  const retryAfterHeader = response.headers.get('Retry-After')
  const retryAfter = retryAfterHeader
    ? Number.parseInt(retryAfterHeader, 10)
    : undefined
  const detail = await parseErrorDetail(response)

  return new AuthApiError('Authentication request failed.', {
    status: response.status,
    retryAfterSeconds: Number.isFinite(retryAfter)
      ? retryAfter
      : undefined,
    detail,
  })
}

function csrfHeaders(token: string): Record<string, string> {
  return {
    Accept: 'application/json',
    'Content-Type': 'application/json',
    'X-CSRFToken': token,
  }
}

async function fetchCsrfToken(): Promise<string> {
  let response: Response

  try {
    response = await fetch(`${AUTH_API_BASE}/csrf/`, {
      method: 'GET',
      credentials: 'include',
      headers: { Accept: 'application/json' },
    })
  } catch {
    throw toNetworkError()
  }

  if (!response.ok) throw await toAuthApiError(response)

  let data: unknown

  try {
    data = await response.json()
  } catch {
    throw new AuthApiError('Invalid CSRF response.', {
      status: response.status,
    })
  }

  if (!isRecord(data) || typeof data.csrfToken !== 'string') {
    throw new AuthApiError('Invalid CSRF response.', {
      status: response.status,
    })
  }

  csrfToken = data.csrfToken
  return csrfToken
}

async function ensureCsrfToken(force = false): Promise<string> {
  if (!force && csrfToken) return csrfToken
  return fetchCsrfToken()
}

async function postWithCsrf(
  path: string,
  body: unknown,
): Promise<Response> {
  let token = await ensureCsrfToken()

  const send = () =>
    fetch(`${AUTH_API_BASE}${path}`, {
      method: 'POST',
      credentials: 'include',
      headers: csrfHeaders(token),
      body: JSON.stringify(body),
    })

  let response: Response

  try {
    response = await send()
  } catch {
    throw toNetworkError()
  }

  if (response.status === 403) {
    await response.text().catch(() => undefined)
    token = await ensureCsrfToken(true)

    try {
      response = await send()
    } catch {
      throw toNetworkError()
    }
  }

  return response
}

export async function requestOtp(
  phoneNumber: string,
): Promise<OtpRequestResponse> {
  const response = await postWithCsrf('/otp/request/', {
    phone_number: phoneNumber,
  })

  if (!response.ok) throw await toAuthApiError(response)

  let data: unknown

  try {
    data = await response.json()
  } catch {
    throw new AuthApiError('Invalid OTP request response.', {
      status: response.status,
    })
  }

  if (!isRecord(data) || typeof data.detail !== 'string') {
    throw new AuthApiError('Invalid OTP request response.', {
      status: response.status,
    })
  }

  return { detail: data.detail }
}

export async function verifyOtp(
  phoneNumber: string,
  code: string,
): Promise<OtpVerifyResponse> {
  const response = await postWithCsrf('/otp/verify/', {
    phone_number: phoneNumber,
    code,
  })

  if (!response.ok) throw await toAuthApiError(response)

  let data: unknown

  try {
    data = await response.json()
  } catch {
    throw new AuthApiError('Invalid OTP verification response.', {
      status: response.status,
    })
  }

  if (
    !isRecord(data) ||
    typeof data.id !== 'number' ||
    typeof data.phone_number !== 'string' ||
    typeof data.phone_verified !== 'boolean' ||
    typeof data.csrfToken !== 'string'
  ) {
    throw new AuthApiError('Invalid OTP verification response.', {
      status: response.status,
    })
  }

  csrfToken = data.csrfToken

  return {
    id: data.id,
    phone_number: data.phone_number,
    first_name: typeof data.first_name === 'string' ? data.first_name : '',
    last_name: typeof data.last_name === 'string' ? data.last_name : '',
    phone_verified: data.phone_verified,
    is_staff: false,
    is_superuser: false,
    permissions: [],
    csrfToken: data.csrfToken,
  }
}

export async function loginStaff(
  phoneNumber: string,
  password: string,
): Promise<AuthenticatedUser> {
  const response = await postWithCsrf('/staff/login/', {
    phone_number: phoneNumber,
    password,
  })

  if (!response.ok) throw await toAuthApiError(response)

  let data: unknown

  try {
    data = await response.json()
  } catch {
    throw new AuthApiError('Invalid staff login response.', {
      status: response.status,
    })
  }

  if (
    !isRecord(data) ||
    typeof data.id !== 'number' ||
    typeof data.phone_number !== 'string' ||
    typeof data.phone_verified !== 'boolean' ||
    data.is_staff !== true ||
    typeof data.csrfToken !== 'string'
  ) {
    throw new AuthApiError('Invalid staff login response.', {
      status: response.status,
    })
  }

  csrfToken = data.csrfToken

  return {
    id: data.id,
    phone_number: data.phone_number,
    first_name: typeof data.first_name === 'string' ? data.first_name : '',
    last_name: typeof data.last_name === 'string' ? data.last_name : '',
    phone_verified: data.phone_verified,
    ...parseAccessFields(data),
  }
}

function parseAccessFields(data: Record<string, unknown>): Pick<
  AuthenticatedUser,
  'is_staff' | 'is_superuser' | 'permissions'
> {
  const permissions = Array.isArray(data.permissions)
    ? data.permissions.filter((item): item is string => typeof item === 'string')
    : []
  const isStaff = data.is_staff === true
  return {
    is_staff: isStaff,
    is_superuser: isStaff && data.is_superuser === true,
    permissions: isStaff ? permissions : [],
  }
}

export async function getCurrentUser(): Promise<AuthenticatedUser | null> {
  let response: Response

  try {
    response = await fetch(`${AUTH_API_BASE}/me/`, {
      method: 'GET',
      credentials: 'include',
      headers: { Accept: 'application/json' },
    })
  } catch {
    throw toNetworkError()
  }

  if (response.status === 401 || response.status === 403) return null
  if (!response.ok) throw await toAuthApiError(response)

  let data: unknown

  try {
    data = await response.json()
  } catch {
    throw new AuthApiError('Invalid current-user response.', {
      status: response.status,
    })
  }

  if (
    !isRecord(data) ||
    typeof data.id !== 'number' ||
    typeof data.phone_number !== 'string' ||
    typeof data.phone_verified !== 'boolean'
  ) {
    throw new AuthApiError('Invalid current-user response.', {
      status: response.status,
    })
  }

  return {
    id: data.id,
    phone_number: data.phone_number,
    first_name: typeof data.first_name === 'string' ? data.first_name : '',
    last_name: typeof data.last_name === 'string' ? data.last_name : '',
    phone_verified: data.phone_verified,
    ...parseAccessFields(data),
  }
}

export async function logout(): Promise<void> {
  const response = await postWithCsrf('/logout/', {})

  if (!response.ok) throw await toAuthApiError(response)
  csrfToken = null
}
