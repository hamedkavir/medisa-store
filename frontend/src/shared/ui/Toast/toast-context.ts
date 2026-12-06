import { createContext } from 'react'

export type ToastTone = 'success' | 'error' | 'info'

export interface ToastOptions {
  message: string
  title?: string
  tone?: ToastTone
  duration?: number
}

export interface ToastRecord {
  id: string
  message: string
  title?: string
  tone: ToastTone
  duration: number
}

export interface ToastContextValue {
  notify: (options: ToastOptions | string) => string
  dismiss: (id: string) => void
}

export const ToastContext = createContext<ToastContextValue | null>(null)
