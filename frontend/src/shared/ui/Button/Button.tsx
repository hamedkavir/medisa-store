import { forwardRef } from 'react'
import type { ButtonHTMLAttributes, ReactNode } from 'react'
import { LoaderCircle } from 'lucide-react'
import { cn } from '@/shared/lib/cn'
import type { ComponentSize } from '@/shared/types'

export type ButtonVariant =
  | 'primary'
  | 'secondary'
  | 'ghost'
  | 'rose'
  | 'sage'

export interface ButtonProps
  extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant
  size?: ComponentSize
  isLoading?: boolean
  loadingLabel?: string
  leadingIcon?: ReactNode
  trailingIcon?: ReactNode
  fullWidth?: boolean
}

const variantClasses: Record<ButtonVariant, string> = {
  primary: 'bg-primary text-on-primary hover:opacity-90',
  secondary:
    'border border-primary bg-surface-white text-on-surface hover:bg-surface-container',
  ghost: 'text-on-surface hover:bg-surface-container',
  rose: 'bg-dusty-pink text-on-dusty-pink hover:opacity-90',
  sage: 'bg-soft-sage text-on-soft-sage hover:opacity-90',
}

const sizeClasses: Record<ComponentSize, string> = {
  sm: 'h-9 px-gutter-md text-label-md',
  md: 'h-11 px-gutter-lg text-label-lg',
  lg: 'h-12 px-gutter-xl text-label-lg',
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  function Button(
    {
      variant = 'primary',
      size = 'md',
      isLoading = false,
      loadingLabel = 'در حال انجام…',
      leadingIcon,
      trailingIcon,
      fullWidth = false,
      disabled,
      className,
      children,
      type = 'button',
      ...props
    },
    ref,
  ) {
    return (
      <button
        ref={ref}
        type={type}
        disabled={disabled || isLoading}
        aria-busy={isLoading || undefined}
        className={cn(
          'inline-flex items-center justify-center gap-gutter-sm rounded-sm font-label transition-colors duration-state-change disabled:cursor-not-allowed disabled:opacity-50',
          variantClasses[variant],
          sizeClasses[size],
          fullWidth && 'w-full',
          className,
        )}
        {...props}
      >
        {isLoading ? (
          <LoaderCircle
            aria-hidden="true"
            className="size-4 animate-spin"
            strokeWidth={1.5}
          />
        ) : (
          leadingIcon
        )}
        {children}
        {isLoading ? (
          <span className="sr-only">{loadingLabel}</span>
        ) : (
          trailingIcon
        )}
      </button>
    )
  },
)
