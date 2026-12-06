import { createContext } from 'react'
import type { AuthenticatedUser } from './types'

export type AuthStatus =
  | 'loading'
  | 'authenticated'
  | 'unauthenticated'
  | 'error'

export interface AuthContextValue {
  user: AuthenticatedUser | null
  status: AuthStatus
  isAuthenticated: boolean
  isLoading: boolean
  error: string | null
  refreshUser: () => Promise<void>
  logout: () => Promise<void>
  setAuthenticatedUser: (user: AuthenticatedUser) => void
  clearAuthentication: () => void
}

export const AuthContext = createContext<AuthContextValue | null>(null)
