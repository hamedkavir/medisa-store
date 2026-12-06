import { Minus, Plus } from 'lucide-react'
import { toPersianDigits } from '@/shared/lib/format'
import { Icon } from '@/shared/ui/Icon'

export interface QuantitySelectorProps {
  value: number
  min?: number
  max: number
  onChange: (value: number) => void
  disabled?: boolean
}

export function QuantitySelector({
  value,
  min = 1,
  max,
  onChange,
  disabled = false,
}: QuantitySelectorProps) {
  const increaseDisabled = disabled || value >= max
  const decreaseDisabled = disabled || value <= min

  return (
    <div
      role="group"
      aria-label="انتخاب تعداد"
      className="inline-flex h-12 items-center rounded-sm border border-outline-variant bg-surface-white"
    >
      <button
        type="button"
        aria-label="افزایش تعداد"
        disabled={increaseDisabled}
        onClick={() => onChange(Math.min(max, value + 1))}
        className="inline-flex h-full items-center justify-center px-gutter-md text-on-surface transition-colors duration-state-change hover:bg-surface-container disabled:cursor-not-allowed disabled:opacity-40"
      >
        <Icon icon={Plus} size="sm" />
      </button>

      <output
        aria-live="polite"
        className="min-w-10 px-gutter-xs text-center font-label text-label-lg text-on-surface tabular-nums"
      >
        {toPersianDigits(value)}
      </output>

      <button
        type="button"
        aria-label="کاهش تعداد"
        disabled={decreaseDisabled}
        onClick={() => onChange(Math.max(min, value - 1))}
        className="inline-flex h-full items-center justify-center px-gutter-md text-on-surface transition-colors duration-state-change hover:bg-surface-container disabled:cursor-not-allowed disabled:opacity-40"
      >
        <Icon icon={Minus} size="sm" />
      </button>
    </div>
  )
}
