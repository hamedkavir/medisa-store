import { cn } from '@/shared/lib/cn'
import type { ProductColorOption, ProductSizeOption } from '../types'

export interface ProductOptionsProps {
  colors?: ProductColorOption[]
  sizes?: ProductSizeOption[]
  selectedColor?: string
  selectedSize?: string
  onColorChange: (value: string) => void
  onSizeChange: (value: string) => void
  disabled?: boolean
}

export function ProductOptions({
  colors = [],
  sizes = [],
  selectedColor,
  selectedSize,
  onColorChange,
  onSizeChange,
  disabled = false,
}: ProductOptionsProps) {
  if (colors.length === 0 && sizes.length === 0) return null

  return (
    <div className="flex flex-col gap-gutter-lg">
      {colors.length > 0 ? (
        <div className="flex flex-col gap-gutter-sm">
          <span className="font-label text-label-lg text-on-surface">
            رنگ:{' '}
            <strong className="font-semibold">
              {selectedColor || 'انتخاب کنید'}
            </strong>
          </span>

          <div
            role="group"
            aria-label="انتخاب رنگ"
            className="flex flex-wrap items-center gap-gutter-sm"
          >
            {colors.map((color) => {
              const unavailable = color.available === false
              const selected = color.name === selectedColor

              return (
                <button
                  key={color.name}
                  type="button"
                  aria-label={`رنگ ${color.name}${unavailable ? ' (ناموجود)' : ''}`}
                  aria-pressed={selected}
                  disabled={disabled || unavailable}
                  onClick={() => onColorChange(color.name)}
                  className={cn(
                    'relative inline-flex size-9 items-center justify-center rounded-full border-2 transition-colors duration-state-change disabled:cursor-not-allowed disabled:opacity-40',
                    selected
                      ? 'border-primary'
                      : 'border-transparent hover:border-outline-variant',
                  )}
                >
                  <span
                    aria-hidden="true"
                    className="size-7 rounded-full border border-outline-variant"
                    style={{ backgroundColor: color.swatch }}
                  />
                  {unavailable ? (
                    <span
                      aria-hidden="true"
                      className="absolute inset-0 rounded-full bg-surface/60"
                    />
                  ) : null}
                </button>
              )
            })}
          </div>
        </div>
      ) : null}

      {sizes.length > 0 ? (
        <div className="flex flex-col gap-gutter-sm">
          <span className="font-label text-label-lg text-on-surface">
            سایز:{' '}
            <strong className="font-semibold">
              {selectedSize || 'انتخاب کنید'}
            </strong>
          </span>

          <div
            role="group"
            aria-label="انتخاب سایز"
            className="grid grid-cols-3 gap-gutter-xs"
          >
            {sizes.map((size) => {
              const unavailable = size.available === false
              const selected = size.label === selectedSize

              return (
                <button
                  key={size.label}
                  type="button"
                  aria-pressed={selected}
                  disabled={disabled || unavailable}
                  onClick={() => onSizeChange(size.label)}
                  className={cn(
                    'rounded-sm border py-gutter-sm font-label text-label-md transition-colors duration-state-change disabled:cursor-not-allowed disabled:bg-surface-container disabled:text-on-surface-muted',
                    selected
                      ? 'border-primary bg-primary text-on-primary'
                      : 'border-outline-variant bg-surface-white text-on-surface hover:border-primary',
                    unavailable && 'line-through',
                  )}
                >
                  {size.label}
                </button>
              )
            })}
          </div>
        </div>
      ) : null}
    </div>
  )
}
