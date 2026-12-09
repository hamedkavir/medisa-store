export interface AuthenticatedUser {
  id: number
  phone_number: string
  first_name: string
  last_name: string
  phone_verified: boolean
  is_staff: boolean
  is_superuser: boolean
  permissions: string[]
}

export interface OtpRequestResponse {
  detail: string
}

export interface OtpVerifyResponse extends AuthenticatedUser {
  csrfToken: string
}

export type LoginStep = 'phone' | 'otp' | 'success'
