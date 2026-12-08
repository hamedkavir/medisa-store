import type { ReactNode } from 'react'
import { AuthProvider } from '@/features/auth/AuthProvider'
import { CartCountProvider } from '@/features/cart/CartCountProvider'
import { ToastProvider } from '@/shared/ui/Toast'

export function Providers({ children }: { children: ReactNode }) {
  return (
    <ToastProvider>
      <AuthProvider>
        <CartCountProvider>{children}</CartCountProvider>
      </AuthProvider>
    </ToastProvider>
  )
}