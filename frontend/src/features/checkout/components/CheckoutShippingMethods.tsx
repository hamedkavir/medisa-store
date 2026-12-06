import { cn } from '@/shared/lib/cn'
import { formatToman } from '@/shared/lib/format'
import type { ShippingMethod } from '../types'

export interface CheckoutShippingMethodsProps {
  methods: ShippingMethod[]
  selectedId?: string
  onChange?: (method: ShippingMethod) => void
  disabled?: boolean
}

export function CheckoutShippingMethods({
  methods,
  selectedId,
  onChange,
  disabled = false,
}: CheckoutShippingMethodsProps) {
  if (methods.length === 0) return null

  return (
    <fieldset className="flex flex-col gap-gutter-sm">
      <legend className="font-title text-title-lg text-on-surface">
        روش ارسال
      </legend>

      <div className="grid gap-gutter-sm sm:grid-cols-2">
        {methods.map((method) => {
          const selected = method.id === selectedId

          return (
            <label
              key={method.id}
              className={cn(
                'flex items-start gap-gutter-sm rounded-sm border p-gutter-md transition-colors duration-state-change',
                selected
                  ? 'border-primary bg-surface-container'
                  : 'border-outline-variant bg-surface-white hover:border-primary',
                disabled && 'opacity-60',
              )}
            >
              <input
                type="radio"
                name="shipping-method"
                className="mt-1 accent-primary"
                checked={selected}
                disabled={disabled || !onChange}
                onChange={() => onChange?.(method)}
              />

              <span className="flex flex-1 flex-col gap-gutter-xs">
                <span className="flex flex-wrap items-center justify-between gap-gutter-sm">
                  <span className="font-title text-title-md text-on-surface">
                    {method.title}
                  </span>
                  {method.price !== undefined ? (
                    <span className="font-label text-label-md text-on-surface tabular-nums">
                      {formatToman(method.price)}
                    </span>
                  ) : null}
                </span>

                {method.description ? (
                  <span className="font-body text-body-sm text-on-surface-muted">
                    {method.description}
                  </span>
                ) : null}

                {method.estimatedDays ? (
                  <span className="font-body text-body-sm text-on-surface-muted">
                    {method.estimatedDays}
                  </span>
                ) : null}
              </span>
            </label>
          )
        })}
      </div>
    </fieldset>
  )
}
