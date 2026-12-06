import type { HTMLAttributes } from 'react'
import { cn } from '@/shared/lib/cn'
import type { ComponentSize, StatusTone } from '@/shared/types'

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  variant?: StatusTone
  size?: ComponentSize
}

const variantClasses: Record<StatusTone, string> = {
  neutral: 'bg-surface-container text-on-surface',
  rose: 'bg-dusty-pink-tint text-dusty-pink-deep',
  sage: 'bg-soft-sage-tint text-soft-sage-deep',
  outline: 'border border-outline-variant text-on-surface-muted',
}

const sizeClasses: Record<ComponentSize, string> = {
  sm: 'px-gutter-sm py-gutter-xs text-label-sm',
  md: 'px-gutter-sm py-gutter-xs text-label-md',
  lg: 'px-gutter-md py-gutter-xs text-label-lg',
}

export function Badge({
  variant = 'neutral',
  size = 'sm',
  className,
  ...props
}: BadgeProps) {
  return (
    <span
      className={cn(
        'inline-flex items-center justify-center gap-gutter-xs rounded-sm font-label',
        variantClasses[variant],
        sizeClasses[size],
        className,
      )}
      {...props}
    />
  )
}
