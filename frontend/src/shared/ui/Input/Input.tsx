import { forwardRef, useId } from 'react'
import type { InputHTMLAttributes } from 'react'
import { cn } from '@/shared/lib/cn'

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string
  error?: string
  helperText?: string
  containerClassName?: string
}

export const Input = forwardRef<HTMLInputElement, InputProps>(
  function Input(
    {
      id,
      label,
      error,
      helperText,
      className,
      containerClassName,
      required,
      'aria-describedby': ariaDescribedBy,
      ...props
    },
    ref,
  ) {
    const generatedId = useId()
    const inputId = id ?? generatedId
    const helperId = `${inputId}-helper`
    const errorId = `${inputId}-error`

    const describedBy =
      [helperText ? helperId : null, error ? errorId : null, ariaDescribedBy]
        .filter(Boolean)
        .join(' ') || undefined

    return (
      <div className={cn('flex flex-col gap-gutter-xs', containerClassName)}>
        {label ? (
          <label
            htmlFor={inputId}
            className="font-label text-label-md text-on-surface"
          >
            {label}
            {required ? (
              <span aria-hidden="true" className="text-error">
                {' '}
                *
              </span>
            ) : null}
          </label>
        ) : null}

        <input
          ref={ref}
          id={inputId}
          required={required}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          className={cn(
            'h-11 w-full rounded-sm border bg-surface-white px-gutter-md font-body text-body-md text-on-surface transition-colors duration-state-change placeholder:text-outline disabled:cursor-not-allowed disabled:bg-surface-container disabled:text-on-surface-muted',
            'focus:border-primary focus:outline-none focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-primary',
            error ? 'border-error' : 'border-outline-variant',
            className,
          )}
          {...props}
        />

        {helperText ? (
          <p
            id={helperId}
            className="font-body text-body-sm text-on-surface-muted"
          >
            {helperText}
          </p>
        ) : null}

        {error ? (
          <p id={errorId} role="alert" className="font-body text-body-sm text-error">
            {error}
          </p>
        ) : null}
      </div>
    )
  },
)
