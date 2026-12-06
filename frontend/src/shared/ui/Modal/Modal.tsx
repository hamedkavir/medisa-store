import { useEffect, useId, useRef } from 'react'
import type { ReactNode } from 'react'
import { X } from 'lucide-react'
import { cn } from '@/shared/lib/cn'
import { Icon } from '@/shared/ui/Icon'

export interface ModalProps {
  open: boolean
  onClose: () => void
  title: string
  description?: string
  children: ReactNode
  footer?: ReactNode
  size?: 'sm' | 'md' | 'lg'
  closeOnBackdrop?: boolean
  showCloseButton?: boolean
}

const sizeClasses = {
  sm: 'max-w-md',
  md: 'max-w-xl',
  lg: 'max-w-3xl',
} as const

export function Modal({
  open,
  onClose,
  title,
  description,
  children,
  footer,
  size = 'md',
  closeOnBackdrop = true,
  showCloseButton = true,
}: ModalProps) {
  const dialogRef = useRef<HTMLDialogElement>(null)
  const restoreFocusRef = useRef<HTMLElement | null>(null)
  const titleId = useId()
  const descriptionId = useId()

  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) return

    if (open) {
      if (!dialog.open) {
        restoreFocusRef.current =
          document.activeElement instanceof HTMLElement
            ? document.activeElement
            : null
        dialog.showModal()
      }
      return
    }

    if (dialog.open) dialog.close()
  }, [open])

  useEffect(() => {
    if (open) return

    const target = restoreFocusRef.current
    if (target?.isConnected) target.focus()
    restoreFocusRef.current = null
  }, [open])

  useEffect(() => {
    return () => {
      const target = restoreFocusRef.current
      if (target?.isConnected) target.focus()
    }
  }, [])

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      aria-describedby={description ? descriptionId : undefined}
      onClose={() => {
        if (open) onClose()
      }}
      onClick={(event) => {
        if (closeOnBackdrop && event.target === dialogRef.current) onClose()
      }}
      className={cn(
        'm-auto w-[calc(100%-2rem)] rounded-sm border border-outline-variant bg-surface-white p-0 text-on-surface backdrop:bg-primary/45',
        sizeClasses[size],
      )}
    >
      <div className="flex max-h-[85svh] flex-col animate-dialog-in">
        <header className="flex items-start justify-between gap-gutter-md border-b border-outline-variant px-gutter-lg py-gutter-md">
          <div className="flex flex-col gap-gutter-xs">
            <h2
              id={titleId}
              className="font-headline text-headline-md text-on-surface"
            >
              {title}
            </h2>
            {description ? (
              <p
                id={descriptionId}
                className="font-body text-body-sm text-on-surface-muted"
              >
                {description}
              </p>
            ) : null}
          </div>

          {showCloseButton ? (
            <button
              type="button"
              onClick={onClose}
              aria-label="بستن"
              className="inline-flex size-9 shrink-0 items-center justify-center rounded-sm text-on-surface-muted transition-colors duration-state-change hover:bg-surface-container hover:text-on-surface"
            >
              <Icon icon={X} size="md" />
            </button>
          ) : null}
        </header>

        <div className="overflow-y-auto px-gutter-lg py-gutter-md font-body text-body-md">
          {children}
        </div>

        {footer ? (
          <footer className="flex flex-wrap items-center justify-end gap-gutter-sm border-t border-outline-variant px-gutter-lg py-gutter-md">
            {footer}
          </footer>
        ) : null}
      </div>
    </dialog>
  )
}
