import { cn } from '@/shared/lib/cn'
import type { PaymentMethod } from '../types'

export interface CheckoutPaymentMethodsProps {
  methods: PaymentMethod[]
  selectedId?: string
  onChange?: (method: PaymentMethod) => void
  disabled?: boolean
}

export function CheckoutPaymentMethods({
  methods,
  selectedId,
  onChange,
  disabled = false,
}: CheckoutPaymentMethodsProps) {
  if (methods.length === 0) return null

  return (
    <fieldset className="flex flex-col gap-gutter-sm">
      <legend className="font-title text-title-lg text-on-surface">
        روش پرداخت
      </legend>

      <div className="grid gap-gutter-sm">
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
                name="payment-method"
                className="mt-1 accent-primary"
                checked={selected}
                disabled={disabled || !onChange}
                onChange={() => onChange?.(method)}
              />

              <span className="flex flex-1 flex-col gap-gutter-xs">
                <span className="font-title text-title-md text-on-surface">
                  {method.title}
                </span>
                {method.description ? (
                  <span className="font-body text-body-sm text-on-surface-muted">
                    {method.description}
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
