export interface AuthenticatedUser {
  id: number
  phone_number: string
  first_name: string
  last_name: string
  phone_verified: boolean
}

export interface OtpRequestResponse {
  detail: string
}

export interface OtpVerifyResponse extends AuthenticatedUser {
  csrfToken: string
}

export type LoginStep = 'phone' | 'otp' | 'success'
