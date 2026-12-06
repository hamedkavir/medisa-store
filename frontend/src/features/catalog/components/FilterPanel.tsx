import type { Dispatch, SetStateAction } from 'react'
import { Check } from 'lucide-react'
import { cn } from '@/shared/lib/cn'
import { formatToman, parseNumericInput, toEnglishDigits } from '@/shared/lib/format'
import { Button } from '@/shared/ui/Button'
import { Icon } from '@/shared/ui/Icon'
import { Input } from '@/shared/ui/Input'
import { colorOptions, sizeOptions } from '../catalog-config'
import type { CatalogFilterState } from '../types'

export interface FilterPanelProps {
  filters: CatalogFilterState
  onChange: Dispatch<SetStateAction<CatalogFilterState>>
  onClear: () => void
  hasActiveFilters: boolean
}

function sanitizePrice(value: string): string {
  return toEnglishDigits(value).replace(/[^\d]/g, '')
}

export function FilterPanel({
  filters,
  onChange,
  onClear,
  hasActiveFilters,
}: FilterPanelProps) {
  const minPrice = filters.minPrice ? parseNumericInput(filters.minPrice) : null
  const maxPrice = filters.maxPrice ? parseNumericInput(filters.maxPrice) : null
  const priceError =
    minPrice !== null && maxPrice !== null && minPrice > maxPrice

  const priceSummary =
    minPrice !== null && maxPrice !== null
      ? `از ${formatToman(minPrice)} تا ${formatToman(maxPrice)}`
      : minPrice !== null
        ? `از ${formatToman(minPrice)}`
        : maxPrice !== null
          ? `تا ${formatToman(maxPrice)}`
          : null

  function toggleSize(sizeId: string) {
    onChange((current) => ({
      ...current,
      sizes: current.sizes.includes(sizeId)
        ? current.sizes.filter((id) => id !== sizeId)
        : [...current.sizes, sizeId],
    }))
  }

  function toggleColor(colorId: string) {
    onChange((current) => ({
      ...current,
      colors: current.colors.includes(colorId)
        ? current.colors.filter((id) => id !== colorId)
        : [...current.colors, colorId],
    }))
  }

  return (
    <div className="flex flex-col gap-gutter-lg">
      <fieldset className="flex flex-col gap-gutter-sm">
        <legend className="font-label text-label-md text-on-surface">
          بازه قیمت
        </legend>

        <div className="grid gap-gutter-sm">
          <Input
            label="از قیمت"
            inputMode="numeric"
            autoComplete="off"
            placeholder="مثلاً 500000"
            value={filters.minPrice}
            onChange={(event) => {
              onChange((current) => ({
                ...current,
                minPrice: sanitizePrice(event.target.value),
              }))
            }}
          />
          <Input
            label="تا قیمت"
            inputMode="numeric"
            autoComplete="off"
            placeholder="مثلاً 2000000"
            value={filters.maxPrice}
            error={
              priceError ? 'حداکثر قیمت باید بیشتر از حداقل باشد.' : undefined
            }
            onChange={(event) => {
              onChange((current) => ({
                ...current,
                maxPrice: sanitizePrice(event.target.value),
              }))
            }}
          />
        </div>

        {priceSummary ? (
          <p className="font-body text-body-sm text-on-surface-muted">
            {priceSummary}
          </p>
        ) : null}
      </fieldset>

      <div className="border-t border-outline-variant" />

      <fieldset className="flex flex-col gap-gutter-sm">
        <legend className="font-label text-label-md text-on-surface">
          سایز
        </legend>

        <div className="flex flex-wrap gap-gutter-xs">
          {sizeOptions.map((size) => {
            const checked = filters.sizes.includes(size.id)

            return (
              <label key={size.id} className="cursor-pointer">
                <input
                  type="checkbox"
                  className="peer sr-only"
                  checked={checked}
                  onChange={() => toggleSize(size.id)}
                />
                <span className="inline-flex min-w-9 items-center justify-center rounded-sm border border-outline-variant bg-surface-white px-gutter-sm py-gutter-xs font-label text-label-sm text-on-surface transition-colors duration-state-change peer-checked:border-primary peer-checked:bg-primary peer-checked:text-on-primary peer-focus-visible:ring-2 peer-focus-visible:ring-primary peer-focus-visible:ring-offset-1">
                  {size.label}
                </span>
              </label>
            )
          })}
        </div>
      </fieldset>

      <div className="border-t border-outline-variant" />

      <fieldset className="flex flex-col gap-gutter-sm">
        <legend className="font-label text-label-md text-on-surface">
          رنگ
        </legend>

        <div className="grid grid-cols-2 gap-gutter-xs">
          {colorOptions.map((color) => {
            const selected = filters.colors.includes(color.id)

            return (
              <button
                key={color.id}
                type="button"
                aria-pressed={selected}
                onClick={() => toggleColor(color.id)}
                className={cn(
                  'inline-flex items-center gap-gutter-sm rounded-sm border px-gutter-sm py-gutter-xs text-start transition-colors duration-state-change',
                  selected
                    ? 'border-primary bg-surface-container'
                    : 'border-outline-variant bg-surface-white hover:border-primary',
                )}
              >
                <span
                  aria-hidden="true"
                  className="size-4 shrink-0 rounded-full border border-outline-variant"
                  style={{ backgroundColor: color.swatch }}
                />
                <span className="font-label text-label-sm text-on-surface">
                  {color.label}
                </span>
                {selected ? (
                  <Icon
                    icon={Check}
                    size="sm"
                    className="ms-auto text-on-surface"
                  />
                ) : null}
              </button>
            )
          })}
        </div>
      </fieldset>

      <div className="border-t border-outline-variant" />

      <Button
        variant="ghost"
        size="sm"
        fullWidth
        disabled={!hasActiveFilters}
        onClick={onClear}
      >
        پاک کردن فیلترها
      </Button>
    </div>
  )
}
