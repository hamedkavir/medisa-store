import type { Dispatch, SetStateAction } from 'react'
import { parseNumericInput, toEnglishDigits } from '@/shared/lib/format'
import { Button } from '@/shared/ui/Button'
import { Input } from '@/shared/ui/Input'
import type { CatalogFilterState } from '../types'

export type FilterAttribute = { slug: string; name: string; data_type: string; options: string[] }

export interface FilterPanelProps {
  filters: CatalogFilterState
  attributes: FilterAttribute[]
  onChange: Dispatch<SetStateAction<CatalogFilterState>>
  onClear: () => void
  hasActiveFilters: boolean
}

function sanitizePrice(value: string) {
  return toEnglishDigits(value).replace(/[^\d]/g, '')
}

export function FilterPanel({ filters, attributes, onChange, onClear, hasActiveFilters }: FilterPanelProps) {
  const minPrice = filters.minPrice ? parseNumericInput(filters.minPrice) : null
  const maxPrice = filters.maxPrice ? parseNumericInput(filters.maxPrice) : null
  const priceError = minPrice !== null && maxPrice !== null && minPrice > maxPrice

  function toggleAttribute(slug: string, value: string) {
    onChange((current) => {
      const selected = current.attributes[slug] ?? []
      const next = selected.includes(value) ? selected.filter((item) => item !== value) : [...selected, value]
      return { ...current, attributes: { ...current.attributes, [slug]: next } }
    })
  }

  return (
    <div className="flex flex-col gap-gutter-lg">
      <fieldset className="flex flex-col gap-gutter-sm">
        <legend className="eyebrow mb-gutter-xs">بازه قیمت</legend>
        <div className="grid grid-cols-2 gap-gutter-sm">
          <Input
            label="از قیمت"
            inputMode="numeric"
            autoComplete="off"
            placeholder="۵۰۰٬۰۰۰"
            value={filters.minPrice}
            onChange={(event) => onChange((current) => ({ ...current, minPrice: sanitizePrice(event.target.value) }))}
          />
          <Input
            label="تا قیمت"
            inputMode="numeric"
            autoComplete="off"
            placeholder="۲٬۰۰۰٬۰۰۰"
            value={filters.maxPrice}
            error={priceError ? 'حداکثر باید بیشتر باشد.' : undefined}
            onChange={(event) => onChange((current) => ({ ...current, maxPrice: sanitizePrice(event.target.value) }))}
          />
        </div>
      </fieldset>

      {attributes
        .filter((attribute) => attribute.data_type === 'option' && attribute.options.length > 0)
        .map((attribute) => (
          <fieldset key={attribute.slug} className="flex flex-col gap-gutter-sm border-t border-outline-variant pt-gutter-md">
            <legend className="eyebrow mb-gutter-xs">{attribute.name}</legend>
            <div className="flex flex-col">
              {attribute.options.map((value) => (
                <label
                  key={value}
                  className="flex cursor-pointer items-center justify-between border-b border-outline-variant/50 py-2 font-body text-body-sm text-on-surface last:border-b-0"
                >
                  <span>{value}</span>
                  <input
                    type="checkbox"
                    className="size-4 accent-primary"
                    checked={(filters.attributes[attribute.slug] ?? []).includes(value)}
                    onChange={() => toggleAttribute(attribute.slug, value)}
                  />
                </label>
              ))}
            </div>
          </fieldset>
        ))}

      <Button variant="ghost" size="sm" fullWidth disabled={!hasActiveFilters} onClick={onClear} className="justify-start px-0 text-on-surface-muted hover:text-on-surface">
        پاک کردن فیلترها
      </Button>
    </div>
  )
}
