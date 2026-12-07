import { useEffect, useState } from 'react'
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
import { normalizeSort, sortOptions } from './catalog-config'
import type { CatalogFilterState, CatalogLoadState } from './types'
import type { FilterAttribute } from './components/FilterPanel'
import { listProductsPage } from '@/shared/lib/storefront-api'
import { api } from '@/shared/lib/api'

type ApiCategory = { id: string; slug: string; name: string; filter_attributes: FilterAttribute[] }

function createEmptyFilters(): CatalogFilterState {
  return {
    minPrice: '',
    maxPrice: '',
    attributes: {},
  }
}

export function CatalogPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [filters, setFilters] = useState<CatalogFilterState>(createEmptyFilters)
  const [isFilterModalOpen, setIsFilterModalOpen] = useState(false)
  const [catalogResult, setCatalogResult] = useState<{ key: string; state: CatalogLoadState }>({ key: '', state: { status: 'loading' } })
  const [categories, setCategories] = useState<ApiCategory[]>([])

  const groupParam = searchParams.get('group')
  const activeCategory = categories.find((category) => category.slug === groupParam)
  const sort = normalizeSort(searchParams.get('sort'))
  const minPrice = filters.minPrice ? parseNumericInput(filters.minPrice) : null
  const maxPrice = filters.maxPrice ? parseNumericInput(filters.maxPrice) : null
  const querySort = sort === 'price-asc' ? 'price_asc' : sort === 'price-desc' ? 'price_desc' : sort === 'name-asc' ? 'name' : sort
  const queryParams = new URLSearchParams()
  if (groupParam) queryParams.set('category', groupParam)
  if (minPrice !== null) queryParams.set('min_price', String(minPrice))
  if (maxPrice !== null) queryParams.set('max_price', String(maxPrice))
  Object.entries(filters.attributes).forEach(([slug, values]) => values.forEach((value) => queryParams.append(`attribute.${slug}`, value)))
  queryParams.set('sort', querySort)
  if (searchParams.get('page')) queryParams.set('page', searchParams.get('page') as string)
  const requestKey = queryParams.toString()
  const filterAttributes = activeCategory?.filter_attributes ?? categories.flatMap((category) => category.filter_attributes).filter((attribute, index, all) => all.findIndex((candidate) => candidate.slug === attribute.slug) === index)

  useEffect(() => { void api<ApiCategory[]>('/catalog/categories/', { guest: false }).then(setCategories).catch(() => setCategories([])) }, [])
  useEffect(() => {
    let active = true
    listProductsPage(new URLSearchParams(requestKey)).then((page) => { if (active) setCatalogResult({ key: requestKey, state: { status: 'success', ...page } }) }).catch(() => { if (active) setCatalogResult({ key: requestKey, state: { status: 'error' } }) })
    return () => { active = false }
  }, [requestKey])

  const catalogState: CatalogLoadState = catalogResult.key === requestKey ? catalogResult.state : { status: 'loading' }

  const hasPriceFilter = minPrice !== null || maxPrice !== null
  const hasActiveFilters =
    Boolean(activeCategory) ||
    hasPriceFilter ||
    Object.values(filters.attributes).some((values) => values.length > 0)
  const activeFilterCount =
    (activeCategory ? 1 : 0) +
    (hasPriceFilter ? 1 : 0) +
    Object.values(filters.attributes).reduce((count, values) => count + values.length, 0)
  const resultCount =
    catalogState.status === 'success' ? catalogState.total ?? catalogState.products.length : null

  const pageTitle = activeCategory
    ? activeCategory.name
    : 'کاتالوگ پوشاک زنانه'
  const pageDescription = activeCategory
    ? `مرور ${activeCategory.name} در کالکشن مدیسا و انتخاب دقیق‌تر با فیلترهای قیمت و ویژگی‌های محصول.`
    : 'مجموعه پوشاک زنانه مدیسا را با فیلترهای قیمت و ویژگی‌های قابل فیلتر مرور کنید.'

  const priceLabel =
    minPrice !== null && maxPrice !== null
      ? `قیمت: از ${formatToman(minPrice)} تا ${formatToman(maxPrice)}`
      : minPrice !== null
        ? `قیمت: از ${formatToman(minPrice)}`
        : maxPrice !== null
          ? `قیمت: تا ${formatToman(maxPrice)}`
          : ''

  const activeFilterChips: ActiveFilterChip[] = []

  if (activeCategory) {
    activeFilterChips.push({
      id: 'category',
      label: activeCategory.name,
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

  for (const [slug, values] of Object.entries(filters.attributes)) for (const value of values) {
    const attribute = filterAttributes.find((candidate) => candidate.slug === slug)
    if (attribute) activeFilterChips.push({ id: `${slug}-${value}`, label: `${attribute.name}: ${value}`, onRemove: () => toggleAttribute(slug, value) })
  }

  function categoryHref(group?: string) {
    const next = new URLSearchParams(searchParams)
    if (group) next.set('group', group)
    else next.delete('group')
    next.delete('page')
    const query = next.toString()
    return query ? `/catalog?${query}` : '/catalog'
  }

  function handleSortChange(event: ChangeEvent<HTMLSelectElement>) {
    const next = new URLSearchParams(searchParams)
    next.set('sort', event.target.value)
    next.delete('page')
    setSearchParams(next)
  }

  function clearCategory() {
    const next = new URLSearchParams(searchParams)
    next.delete('group')
    next.delete('page')
    setSearchParams(next)
  }

  function clearPrice() {
    setFilters((current) => ({
      ...current,
      minPrice: '',
      maxPrice: '',
    }))
    resetPage()
  }

  function resetPage() {
    const next = new URLSearchParams(searchParams)
    next.delete('page')
    setSearchParams(next)
  }

  function changeFilters(action: Parameters<typeof setFilters>[0]) {
    setFilters(action)
    resetPage()
  }

  function toggleAttribute(slug: string, value: string) {
    setFilters((current) => {
      const selected = current.attributes[slug] ?? []
      const values = selected.includes(value) ? selected.filter((item) => item !== value) : [...selected, value]
      return { ...current, attributes: { ...current.attributes, [slug]: values } }
    })
    resetPage()
  }

  function clearAllFilters() {
    setFilters(createEmptyFilters())
    const next = new URLSearchParams(searchParams)
    next.delete('group')
    next.delete('page')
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
        {activeCategory ? (
          <>
            <span aria-hidden="true">/</span>
            <span className="text-on-surface">{activeCategory.name}</span>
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
        {[{ id: 'all', slug: '', name: 'همه پوشاک' }, ...categories].map((category) => {
          const isActive = (activeCategory?.slug ?? '') === category.slug

          return (
            <Link
              key={category.id}
              to={categoryHref(category.slug || undefined)}
              aria-current={isActive ? 'page' : undefined}
              className={cn(
                'shrink-0 rounded-sm border px-gutter-md py-gutter-sm font-label text-label-lg transition-colors duration-state-change',
                isActive
                  ? 'border-primary bg-primary text-on-primary'
                  : 'border-outline-variant bg-surface-white text-on-surface hover:border-primary',
              )}
            >
              {category.name}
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
                attributes={filterAttributes}
                onChange={changeFilters}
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
          {catalogState.status === 'success' && (catalogState.nextPage || catalogState.previousPage) ? <nav aria-label="صفحه‌های کاتالوگ" className="mt-gutter-lg flex items-center justify-center gap-gutter-md"><Button variant="secondary" size="sm" disabled={!catalogState.previousPage} onClick={() => { const next = new URLSearchParams(searchParams); if (catalogState.previousPage === 1) next.delete('page'); else if (catalogState.previousPage) next.set('page', String(catalogState.previousPage)); setSearchParams(next) }}>صفحه قبل</Button><span className="font-label text-label-sm">صفحه {formatNumberFa(Number(searchParams.get('page') ?? 1))}</span><Button variant="secondary" size="sm" disabled={!catalogState.nextPage} onClick={() => { const next = new URLSearchParams(searchParams); if (catalogState.nextPage) next.set('page', String(catalogState.nextPage)); setSearchParams(next) }}>صفحه بعد</Button></nav> : null}
        </div>
      </div>

      <Modal
        open={isFilterModalOpen}
        onClose={() => setIsFilterModalOpen(false)}
        title="فیلترها"
        description="بازه قیمت و ویژگی‌های قابل فیلتر را انتخاب کنید."
        size="md"
        footer={
          <Button size="sm" onClick={() => setIsFilterModalOpen(false)}>
            مشاهده نتایج
          </Button>
        }
      >
        <FilterPanel
          filters={filters}
          attributes={filterAttributes}
          onChange={changeFilters}
          onClear={clearAllFilters}
          hasActiveFilters={hasActiveFilters}
        />
      </Modal>
    </section>
  )
}
