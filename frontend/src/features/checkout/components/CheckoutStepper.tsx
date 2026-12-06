import { cn } from '@/shared/lib/cn'
import { toPersianDigits } from '@/shared/lib/format'
import type { CheckoutStepId } from '../types'

const steps = [
  { id: 'customer', label: 'اطلاعات مشتری' },
  { id: 'address', label: 'آدرس تحویل' },
  { id: 'review', label: 'بازبینی سفارش' },
  { id: 'payment', label: 'پرداخت' },
] as const satisfies ReadonlyArray<{
  id: CheckoutStepId
  label: string
}>

export interface CheckoutStepperProps {
  currentStepId?: CheckoutStepId
}

export function CheckoutStepper({ currentStepId }: CheckoutStepperProps) {
  const currentIndex = currentStepId
    ? steps.findIndex((step) => step.id === currentStepId)
    : -1

  return (
    <nav
      aria-label="مراحل خرید"
      className="rounded-sm border border-outline-variant bg-surface-white p-gutter-sm lg:p-gutter-md"
    >
      <ol className="grid grid-cols-4 gap-gutter-xs lg:gap-gutter-sm">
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
              className="flex flex-col items-center gap-gutter-xs text-center lg:flex-row lg:gap-gutter-xs lg:text-start"
            >
              <span
                className={cn(
                  'inline-flex size-6 shrink-0 items-center justify-center rounded-full font-label text-label-sm tabular-nums',
                  status === 'complete'
                    ? 'bg-soft-sage text-on-soft-sage'
                    : status === 'current'
                      ? 'bg-primary text-on-primary'
                      : 'border border-outline-variant bg-surface-container text-on-surface-muted',
                )}
              >
                {toPersianDigits(index + 1)}
              </span>

              <span
                className={cn(
                  'font-label text-label-sm lg:text-label-lg',
                  status === 'current'
                    ? 'font-semibold text-primary'
                    : status === 'complete'
                      ? 'text-soft-sage-deep'
                      : 'text-on-surface-muted',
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
