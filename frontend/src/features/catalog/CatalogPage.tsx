import { useState } from 'react'
import type { ChangeEvent } from 'react'
import { ChevronDown, SlidersHorizontal } from 'lucide-react'
import { Link, useSearchParams } from 'react-router'
import { cn } from '@/shared/lib/cn'
import {
  formatNumberFa,
  formatToman,
  parseNumericInput,
} from '@/shared/lib/format'
import { Button } from '@/shared/ui/Button'
import { Icon } from '@/shared/ui/Icon'
import { Modal } from '@/shared/ui/Modal'
import { ActiveFilters } from './components/ActiveFilters'
import type { ActiveFilterChip } from './components/ActiveFilters'
import { CatalogResults } from './components/CatalogResults'
import { FilterPanel } from './components/FilterPanel'
import {
  catalogCategories,
  colorOptions,
  normalizeSort,
  sizeOptions,
  sortOptions,
} from './catalog-config'
import type { CatalogFilterState, CatalogLoadState } from './types'

const catalogState: CatalogLoadState = {
  status: 'success',
  products: [],
}

function createEmptyFilters(): CatalogFilterState {
  return {
    minPrice: '',
    maxPrice: '',
    sizes: [],
    colors: [],
  }
}

export function CatalogPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [filters, setFilters] = useState<CatalogFilterState>(createEmptyFilters)
  const [isFilterModalOpen, setIsFilterModalOpen] = useState(false)

  const groupParam = searchParams.get('group')
  const activeCategory =
    catalogCategories.find((category) => category.group === groupParam) ??
    catalogCategories[0]
  const sort = normalizeSort(searchParams.get('sort'))

  const minPrice = filters.minPrice ? parseNumericInput(filters.minPrice) : null
  const maxPrice = filters.maxPrice ? parseNumericInput(filters.maxPrice) : null
  const hasPriceFilter = minPrice !== null || maxPrice !== null
  const hasActiveFilters =
    Boolean(activeCategory.group) ||
    hasPriceFilter ||
    filters.sizes.length > 0 ||
    filters.colors.length > 0
  const activeFilterCount =
    (activeCategory.group ? 1 : 0) +
    (hasPriceFilter ? 1 : 0) +
    filters.sizes.length +
    filters.colors.length
  const resultCount =
    catalogState.status === 'success' ? catalogState.products.length : null

  const pageTitle = activeCategory.group
    ? activeCategory.label
    : 'کاتالوگ پوشاک زنانه'
  const pageDescription = activeCategory.group
    ? `مرور ${activeCategory.label} در کالکشن مدیسا؛ با فیلترهای قیمت، سایز و رنگ انتخاب دقیق‌تری داشته باشید.`
    : 'مجموعه پوشاک زنانه مدیسا را مرور کنید و با فیلترهای قیمت، سایز و رنگ انتخاب دقیق‌تری داشته باشید.'

  const priceLabel =
    minPrice !== null && maxPrice !== null
      ? `قیمت: از ${formatToman(minPrice)} تا ${formatToman(maxPrice)}`
      : minPrice !== null
        ? `قیمت: از ${formatToman(minPrice)}`
        : maxPrice !== null
          ? `قیمت: تا ${formatToman(maxPrice)}`
          : ''

  const activeFilterChips: ActiveFilterChip[] = []

  if (activeCategory.group) {
    activeFilterChips.push({
      id: 'category',
      label: activeCategory.label,
      onRemove: clearCategory,
    })
  }

  if (hasPriceFilter) {
    activeFilterChips.push({
      id: 'price',
      label: priceLabel,
      onRemove: clearPrice,
    })
  }

  for (const sizeId of filters.sizes) {
    const size = sizeOptions.find((option) => option.id === sizeId)
    if (size) {
      activeFilterChips.push({
        id: `size-${sizeId}`,
        label: `سایز ${size.label}`,
        onRemove: () => toggleSize(sizeId),
      })
    }
  }

  for (const colorId of filters.colors) {
    const color = colorOptions.find((option) => option.id === colorId)
    if (color) {
      activeFilterChips.push({
        id: `color-${colorId}`,
        label: `رنگ ${color.label}`,
        onRemove: () => toggleColor(colorId),
      })
    }
  }

  function categoryHref(group?: string) {
    const next = new URLSearchParams(searchParams)
    if (group) next.set('group', group)
    else next.delete('group')
    const query = next.toString()
    return query ? `/catalog?${query}` : '/catalog'
  }

  function handleSortChange(event: ChangeEvent<HTMLSelectElement>) {
    const next = new URLSearchParams(searchParams)
    next.set('sort', event.target.value)
    setSearchParams(next)
  }

  function clearCategory() {
    const next = new URLSearchParams(searchParams)
    next.delete('group')
    setSearchParams(next)
  }

  function clearPrice() {
    setFilters((current) => ({
      ...current,
      minPrice: '',
      maxPrice: '',
    }))
  }

  function toggleSize(sizeId: string) {
    setFilters((current) => ({
      ...current,
      sizes: current.sizes.includes(sizeId)
        ? current.sizes.filter((id) => id !== sizeId)
        : [...current.sizes, sizeId],
    }))
  }

  function toggleColor(colorId: string) {
    setFilters((current) => ({
      ...current,
      colors: current.colors.includes(colorId)
        ? current.colors.filter((id) => id !== colorId)
        : [...current.colors, colorId],
    }))
  }

  function clearAllFilters() {
    setFilters(createEmptyFilters())
    const next = new URLSearchParams(searchParams)
    next.delete('group')
    setSearchParams(next)
  }

  return (
    <section className="mx-auto w-full max-w-7xl px-page-margin-mobile py-section lg:px-page-margin">
      <nav
        aria-label="مسیر صفحه"
        className="flex flex-wrap items-center gap-gutter-xs font-label text-label-md text-on-surface-muted"
      >
        <Link
          to="/"
          className="transition-colors duration-state-change hover:text-on-surface"
        >
          خانه
        </Link>
        <span aria-hidden="true">/</span>
        <Link
          to="/catalog"
          className="transition-colors duration-state-change hover:text-on-surface"
        >
          کاتالوگ
        </Link>
        {activeCategory.group ? (
          <>
            <span aria-hidden="true">/</span>
            <span className="text-on-surface">{activeCategory.label}</span>
          </>
        ) : null}
      </nav>

      <header className="mt-gutter-md flex flex-col gap-gutter-sm">
        <h1 className="font-display text-display-lg-mobile text-on-surface text-balance lg:text-display-lg">
          {pageTitle}
        </h1>
        <p className="max-w-prose font-body text-body-lg text-on-surface-muted text-pretty">
          {pageDescription}
        </p>
      </header>

      <nav
        aria-label="دسته‌بندی محصولات"
        className="no-scrollbar mt-gutter-lg flex gap-gutter-sm overflow-x-auto pb-gutter-xs lg:flex-wrap lg:overflow-visible"
      >
        {catalogCategories.map((category) => {
          const isActive = activeCategory.id === category.id

          return (
            <Link
              key={category.id}
              to={categoryHref(category.group)}
              aria-current={isActive ? 'page' : undefined}
              className={cn(
                'shrink-0 rounded-sm border px-gutter-md py-gutter-sm font-label text-label-lg transition-colors duration-state-change',
                isActive
                  ? 'border-primary bg-primary text-on-primary'
                  : 'border-outline-variant bg-surface-white text-on-surface hover:border-primary',
              )}
            >
              {category.label}
            </Link>
          )
        })}
      </nav>

      <div className="mt-gutter-xl grid gap-gutter-xl lg:grid-cols-[16rem_minmax(0,1fr)] lg:items-start">
        <aside className="hidden lg:block">
          <div className="sticky top-24">
            <h2 className="font-title text-title-lg text-on-surface">
              فیلترها
            </h2>
            <div className="mt-gutter-md">
              <FilterPanel
                filters={filters}
                onChange={setFilters}
                onClear={clearAllFilters}
                hasActiveFilters={hasActiveFilters}
              />
            </div>
          </div>
        </aside>

        <div className="min-w-0">
          <div className="flex flex-col gap-gutter-sm border-y border-outline-variant py-gutter-sm sm:flex-row sm:items-center sm:justify-between">
            <p
              className="font-label text-label-md text-on-surface-muted"
              aria-live="polite"
            >
              {resultCount === null
                ? 'در حال بارگذاری…'
                : `${formatNumberFa(resultCount)} محصول`}
            </p>

            <div className="flex flex-col gap-gutter-sm sm:flex-row sm:items-center">
              <Button
                variant="secondary"
                size="sm"
                fullWidth
                className="sm:w-auto lg:hidden"
                aria-label="باز کردن فیلترها"
                aria-haspopup="dialog"
                aria-expanded={isFilterModalOpen}
                onClick={() => setIsFilterModalOpen(true)}
              >
                <Icon icon={SlidersHorizontal} size="sm" />
                فیلترها
                {activeFilterCount > 0 ? (
                  <span className="inline-flex min-w-4 items-center justify-center rounded-full bg-primary px-1 font-label text-label-sm text-on-primary">
                    {formatNumberFa(activeFilterCount)}
                  </span>
                ) : null}
              </Button>

              <div className="relative w-full sm:w-auto">
                <label htmlFor="catalog-sort" className="sr-only">
                  مرتب‌سازی محصولات
                </label>
                <select
                  id="catalog-sort"
                  value={sort}
                  onChange={handleSortChange}
                  className="h-9 w-full cursor-pointer appearance-none rounded-sm border border-outline-variant bg-surface-white pe-9 ps-gutter-md font-label text-label-md text-on-surface transition-colors duration-state-change focus:border-primary focus:outline-none focus-visible:ring-1 focus-visible:ring-primary sm:w-auto"
                >
                  {sortOptions.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
                <Icon
                  icon={ChevronDown}
                  size="sm"
                  className="pointer-events-none absolute end-gutter-sm top-1/2 -translate-y-1/2 text-on-surface-muted"
                />
              </div>
            </div>
          </div>

          {activeFilterChips.length > 0 ? (
            <div className="pt-gutter-sm">
              <ActiveFilters
                chips={activeFilterChips}
                onClearAll={clearAllFilters}
              />
            </div>
          ) : null}

          <div className="mt-gutter-md">
            <CatalogResults
              state={catalogState}
              hasActiveFilters={hasActiveFilters}
              onClearFilters={clearAllFilters}
            />
          </div>
        </div>
      </div>

      <Modal
        open={isFilterModalOpen}
        onClose={() => setIsFilterModalOpen(false)}
        title="فیلترها"
        description="بازه قیمت، سایز و رنگ را انتخاب کنید."
        size="md"
        footer={
          <Button size="sm" onClick={() => setIsFilterModalOpen(false)}>
            مشاهده نتایج
          </Button>
        }
      >
        <FilterPanel
          filters={filters}
          onChange={setFilters}
          onClear={clearAllFilters}
          hasActiveFilters={hasActiveFilters}
        />
      </Modal>
    </section>
  )
}
