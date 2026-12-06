import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { CheckCircle2, Info, X, XCircle } from 'lucide-react'
import { cn } from '@/shared/lib/cn'
import { Icon } from '@/shared/ui/Icon'
import { ToastContext } from './toast-context'
import type { ToastOptions, ToastRecord, ToastTone } from './toast-context'

const toneIcon = {
  success: CheckCircle2,
  error: XCircle,
  info: Info,
} as const

const toneIconClasses: Record<ToastTone, string> = {
  success: 'text-soft-sage',
  error: 'text-dusty-pink',
  info: 'text-warm-ivory',
}

interface ToastItemProps {
  toast: ToastRecord
  onDismiss: (id: string) => void
}

function ToastItem({ toast, onDismiss }: ToastItemProps) {
  useEffect(() => {
    if (toast.duration <= 0) return

    const timer = window.setTimeout(() => {
      onDismiss(toast.id)
    }, toast.duration)

    return () => window.clearTimeout(timer)
  }, [onDismiss, toast.duration, toast.id])

  return (
    <div
      role={toast.tone === 'error' ? 'alert' : 'status'}
      aria-live={toast.tone === 'error' ? 'assertive' : 'polite'}
      aria-atomic="true"
      className="pointer-events-auto flex w-full items-start gap-gutter-sm rounded-sm border border-outline/60 bg-primary px-gutter-md py-gutter-sm text-on-primary animate-toast-in"
    >
      <Icon
        icon={toneIcon[toast.tone]}
        size="md"
        className={cn('mt-0.5', toneIconClasses[toast.tone])}
      />

      <div className="flex min-w-0 flex-1 flex-col gap-0.5">
        {toast.title ? (
          <p className="font-label text-label-md text-on-primary">
            {toast.title}
          </p>
        ) : null}
        <p className="font-body text-body-sm text-on-primary/80">
          {toast.message}
        </p>
      </div>

      <button
        type="button"
        onClick={() => onDismiss(toast.id)}
        aria-label="بستن اعلان"
        className="inline-flex size-7 shrink-0 items-center justify-center rounded-sm text-on-primary/70 transition-colors duration-state-change hover:bg-white/10 hover:text-on-primary"
      >
        <Icon icon={X} size="sm" />
      </button>
    </div>
  )
}

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastRecord[]>([])
  const toastCounter = useRef(0)

  const dismiss = useCallback((id: string) => {
    setToasts((current) => current.filter((toast) => toast.id !== id))
  }, [])

  const notify = useCallback((options: ToastOptions | string) => {
    const normalized: ToastOptions =
      typeof options === 'string' ? { message: options } : options

    toastCounter.current += 1
    const id = `toast-${Date.now()}-${toastCounter.current}`

    const record: ToastRecord = {
      id,
      message: normalized.message,
      title: normalized.title,
      tone: normalized.tone ?? 'info',
      duration: normalized.duration ?? 4000,
    }

    setToasts((current) => [...current.slice(-2), record])
    return id
  }, [])

  const value = useMemo(() => ({ notify, dismiss }), [dismiss, notify])

  return (
    <ToastContext.Provider value={value}>
      {children}

      <div className="pointer-events-none fixed inset-x-gutter-md bottom-[calc(5rem+env(safe-area-inset-bottom))] z-60 flex flex-col items-stretch gap-gutter-sm sm:inset-x-auto sm:left-gutter-lg sm:w-full sm:max-w-sm lg:bottom-gutter-lg">
        {toasts.map((toast) => (
          <ToastItem key={toast.id} toast={toast} onDismiss={dismiss} />
        ))}
      </div>
    </ToastContext.Provider>
  )
}
