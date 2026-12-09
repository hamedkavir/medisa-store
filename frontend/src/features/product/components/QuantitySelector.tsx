import { Minus, Plus } from 'lucide-react'
import { toPersianDigits } from '@/shared/lib/format'
import { Icon } from '@/shared/ui/Icon'

export interface QuantitySelectorProps {
  value: number
  min?: number
  max: number
  onChange: (value: number) => void
  disabled?: boolean
  compact?: boolean
}

export function QuantitySelector({
  value,
  min = 1,
  max,
  onChange,
  disabled = false,
  compact = false,
}: QuantitySelectorProps) {
  const increaseDisabled = disabled || value >= max
  const decreaseDisabled = disabled || value <= min
  const heightClass = compact ? 'h-10' : 'h-12'
  const buttonPaddingClass = compact ? 'px-gutter-sm' : 'px-gutter-md'
  const outputWidthClass = compact ? 'min-w-8' : 'min-w-10'
  const outputTextClass = compact ? 'text-label-md' : 'text-label-lg'

  return (
    <div
      role="group"
      aria-label="انتخاب تعداد"
      className={`inline-flex ${heightClass} items-center rounded-sm border border-outline-variant bg-surface-white`}
    >
      <button
        type="button"
        aria-label="افزایش تعداد"
        disabled={increaseDisabled}
        onClick={() => onChange(Math.min(max, value + 1))}
        className={`inline-flex h-full items-center justify-center ${buttonPaddingClass} text-on-surface transition-colors duration-state-change hover:bg-surface-container disabled:cursor-not-allowed disabled:opacity-40`}
      >
        <Icon icon={Plus} size="sm" />
      </button>

      <output
        aria-live="polite"
        className={`${outputWidthClass} px-gutter-xs text-center font-label ${outputTextClass} text-on-surface tabular-nums`}
      >
        {toPersianDigits(value)}
      </output>

      <button
        type="button"
        aria-label="کاهش تعداد"
        disabled={decreaseDisabled}
        onClick={() => onChange(Math.max(min, value - 1))}
        className={`inline-flex h-full items-center justify-center ${buttonPaddingClass} text-on-surface transition-colors duration-state-change hover:bg-surface-container disabled:cursor-not-allowed disabled:opacity-40`}
      >
        <Icon icon={Minus} size="sm" />
      </button>
    </div>
  )
}
