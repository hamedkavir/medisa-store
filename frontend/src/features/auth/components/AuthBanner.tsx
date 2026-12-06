import type { ReactNode } from 'react'
import { AlertCircle, CheckCircle2, Info } from 'lucide-react'
import { cn } from '@/shared/lib/cn'
import { Icon } from '@/shared/ui/Icon'

export type AuthBannerTone = 'error' | 'success' | 'info'

const toneClasses: Record<AuthBannerTone, string> = {
  error: 'bg-error-container text-on-error-container',
  success: 'bg-soft-sage-tint text-soft-sage-deep',
  info: 'bg-surface-container text-on-surface',
}

const toneIcons = {
  error: AlertCircle,
  success: CheckCircle2,
  info: Info,
} as const

export interface AuthBannerProps {
  tone?: AuthBannerTone
  children: ReactNode
}

export function AuthBanner({ tone = 'info', children }: AuthBannerProps) {
  return (
    <div
      role={tone === 'error' ? 'alert' : 'status'}
      aria-live={tone === 'error' ? 'assertive' : 'polite'}
      className={cn(
        'flex items-start gap-gutter-xs rounded-sm px-gutter-md py-gutter-sm font-body text-body-sm',
        toneClasses[tone],
      )}
    >
      <Icon icon={toneIcons[tone]} size="sm" className="mt-0.5 shrink-0" />
      <span>{children}</span>
    </div>
  )
}
