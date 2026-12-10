import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { getCurrentUser, logout as logoutRequest } from './auth-service'
import { AuthContext } from './auth-context'
import type { AuthContextValue, AuthStatus } from './auth-context'
import type { AuthenticatedUser } from './types'
import { api, clearGuestToken, getGuestToken } from '@/shared/lib/api'

const AUTH_LOAD_ERROR =
  'دریافت اطلاعات حساب انجام نشد. لطفاً دوباره تلاش کنید.'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthenticatedUser | null>(null)
  const [status, setStatus] = useState<AuthStatus>('loading')
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const inFlightRef = useRef<Promise<void> | null>(null)
  const requestIdRef = useRef(0)
  const authVersionRef = useRef(0)

  const invalidatePending = useCallback(() => {
    authVersionRef.current += 1
    requestIdRef.current += 1
    inFlightRef.current = null
  }, [])

  const refreshUser = useCallback(async (): Promise<void> => {
    if (inFlightRef.current) return inFlightRef.current

    const requestId = ++requestIdRef.current
    const authVersion = authVersionRef.current

    setIsLoading(true)
    setError(null)

    const request = (async () => {
      try {
        const currentUser = await getCurrentUser()

        if (
          requestId !== requestIdRef.current ||
          authVersion !== authVersionRef.current
        ) {
          return
        }

        if (currentUser) {
          setUser(currentUser)
          setStatus('authenticated')
        } else {
          setUser(null)
          setStatus('unauthenticated')
        }
      } catch {
        if (
          requestId !== requestIdRef.current ||
          authVersion !== authVersionRef.current
        ) {
          return
        }

        setStatus('error')
        setError(AUTH_LOAD_ERROR)
      } finally {
        if (requestId === requestIdRef.current) {
          setIsLoading(false)
          inFlightRef.current = null
        }
      }
    })()

    inFlightRef.current = request
    return request
  }, [])

  useEffect(() => {
    void refreshUser()
  }, [refreshUser])

  useEffect(() => {
    if (!user || user.is_staff || !getGuestToken()) return

    void Promise.allSettled([
      api('/cart/merge/', { method: 'POST' }),
      api('/wishlist/merge/', { method: 'POST' }),
    ])
  }, [user])

  const setAuthenticatedUser = useCallback(
    (nextUser: AuthenticatedUser) => {
      invalidatePending()
      setUser(nextUser)
      setStatus('authenticated')
      setIsLoading(false)
      setError(null)
    },
    [invalidatePending],
  )

  const clearAuthentication = useCallback(() => {
    invalidatePending()
    setUser(null)
    setStatus('unauthenticated')
    setIsLoading(false)
    setError(null)
  }, [invalidatePending])

  const logout = useCallback(async () => {
    const wasStaff = user?.is_staff === true

    await logoutRequest()

    if (!wasStaff) {
      clearGuestToken()
    }

    clearAuthentication()
  }, [clearAuthentication, user])

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      status,
      isAuthenticated: user !== null,
      isLoading,
      error,
      refreshUser,
      logout,
      setAuthenticatedUser,
      clearAuthentication,
    }),
    [
      user,
      status,
      isLoading,
      error,
      refreshUser,
      logout,
      setAuthenticatedUser,
      clearAuthentication,
    ],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
