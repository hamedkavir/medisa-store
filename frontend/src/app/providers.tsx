import type { ReactNode } from 'react'
import { AuthProvider } from '@/features/auth/AuthProvider'
import { ToastProvider } from '@/shared/ui/Toast'

export function Providers({ children }: { children: ReactNode }) {
  return (
    <ToastProvider>
      <AuthProvider>{children}</AuthProvider>
    </ToastProvider>
  )
}
