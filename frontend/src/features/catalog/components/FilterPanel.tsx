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

function sanitizePrice(value: string) { return toEnglishDigits(value).replace(/[^\d]/g, '') }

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
  return <div className="flex flex-col gap-gutter-lg"><fieldset className="flex flex-col gap-gutter-sm"><legend className="font-label text-label-md text-on-surface">بازه قیمت</legend><div className="grid gap-gutter-sm"><Input label="از قیمت" inputMode="numeric" autoComplete="off" placeholder="مثلاً 500000" value={filters.minPrice} onChange={(event) => onChange((current) => ({ ...current, minPrice: sanitizePrice(event.target.value) }))} /><Input label="تا قیمت" inputMode="numeric" autoComplete="off" placeholder="مثلاً 2000000" value={filters.maxPrice} error={priceError ? 'حداکثر قیمت باید بیشتر از حداقل باشد.' : undefined} onChange={(event) => onChange((current) => ({ ...current, maxPrice: sanitizePrice(event.target.value) }))} /></div></fieldset>{attributes.filter((attribute) => attribute.data_type === 'option' && attribute.options.length > 0).map((attribute) => <fieldset key={attribute.slug} className="flex flex-col gap-gutter-sm border-t border-outline-variant pt-gutter-md"><legend className="font-label text-label-md text-on-surface">{attribute.name}</legend><div className="flex flex-wrap gap-gutter-xs">{attribute.options.map((value) => <label key={value} className="cursor-pointer"><input type="checkbox" className="peer sr-only" checked={(filters.attributes[attribute.slug] ?? []).includes(value)} onChange={() => toggleAttribute(attribute.slug, value)} /><span className="inline-flex items-center justify-center rounded-sm border border-outline-variant bg-surface-white px-gutter-sm py-gutter-xs font-label text-label-sm text-on-surface peer-checked:border-primary peer-checked:bg-primary peer-checked:text-on-primary peer-focus-visible:ring-2 peer-focus-visible:ring-primary">{value}</span></label>)}</div></fieldset>)}<div className="border-t border-outline-variant"/><Button variant="ghost" size="sm" fullWidth disabled={!hasActiveFilters} onClick={onClear}>پاک کردن فیلترها</Button></div>
}
