import { cn } from '@/shared/lib/cn'
import { toPersianDigits } from '@/shared/lib/format'
import type { CheckoutStepId } from '../types'

const steps = [
  { id: 'customer', label: 'اطلاعات مشتری' },
  { id: 'address', label: 'آدرس تحویل' },
  { id: 'review', label: 'بازبینی سفارش' },
  { id: 'payment', label: 'پرداخت' },
] as const satisfies ReadonlyArray<{ id: CheckoutStepId; label: string }>

export interface CheckoutStepperProps {
  currentStepId?: CheckoutStepId
}

export function CheckoutStepper({ currentStepId }: CheckoutStepperProps) {
  const currentIndex = currentStepId
    ? steps.findIndex((step) => step.id === currentStepId)
    : -1

  return (
    <nav aria-label="مراحل خرید" className="border-y border-outline-variant py-gutter-sm">
      <ol className="no-scrollbar flex items-center gap-gutter-lg overflow-x-auto">
        {steps.map((step, index) => {
          const status =
            currentIndex === -1
              ? 'upcoming'
              : index < currentIndex
                ? 'complete'
                : index === currentIndex
                  ? 'current'
                  : 'upcoming'

          return (
            <li
              key={step.id}
              aria-current={status === 'current' ? 'step' : undefined}
              className="flex shrink-0 items-baseline gap-gutter-sm"
            >
              <span
                className={cn(
                  'font-brand text-[11px] tracking-[0.16em]',
                  status === 'current'
                    ? 'text-dusty-pink-deep'
                    : status === 'complete'
                      ? 'text-soft-sage-deep'
                      : 'text-on-surface-muted',
                )}
              >
                {toPersianDigits(index + 1).padStart(2, '۰')}
              </span>
              <span
                className={cn(
                  'border-b pb-1 font-label text-label-md transition-colors',
                  status === 'current'
                    ? 'border-primary text-on-surface'
                    : status === 'complete'
                      ? 'border-transparent text-soft-sage-deep'
                      : 'border-transparent text-on-surface-muted',
                )}
              >
                {step.label}
              </span>
            </li>
          )
        })}
      </ol>
    </nav>
  )
}
