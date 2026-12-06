import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { formatNumberFa } from '@/shared/lib/format'
import { SearchForm } from './components/SearchForm'
import { SearchResults } from './components/SearchResults'
import type { SearchLoadState } from './types'

const suggestedSearches = [
  'مانتو',
  'پیراهن',
  'شلوار',
  'دامن',
  'اکسسوری',
  'تخفیف‌ها',
]

function getResultSummary(state: SearchLoadState): string | null {
  switch (state.status) {
    case 'success':
      return `${formatNumberFa(state.products.length)} نتیجه`
    case 'loading':
      return 'در حال جستجو…'
    case 'error':
      return 'خطا در جستجو'
    default:
      return null
  }
}

export function SearchPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [recentSearches, setRecentSearches] = useState<string[]>([])

  const urlQuery = searchParams.get('q')?.trim() ?? ''
  const searchState: SearchLoadState = urlQuery
    ? { status: 'success', products: [] }
    : { status: 'idle' }

  const resultSummary = getResultSummary(searchState)

  function handleSearch(value: string) {
    const trimmedQuery = value.trim()

    if (trimmedQuery) {
      setRecentSearches((current) =>
        [
          trimmedQuery,
          ...current.filter((item) => item !== trimmedQuery),
        ].slice(0, 5),
      )
    }

    const next = new URLSearchParams(searchParams)
    if (trimmedQuery) next.set('q', trimmedQuery)
    else next.delete('q')
    setSearchParams(next)
  }

  function clearSearch() {
    const next = new URLSearchParams(searchParams)
    next.delete('q')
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
        <span className="text-on-surface">جستجو</span>
      </nav>

      <div className="mt-gutter-md border border-outline-variant bg-surface-white p-gutter-lg lg:p-gutter-xl">
        <header className="flex flex-col gap-gutter-xs">
          <h1 className="font-headline text-headline-md text-on-surface">
            جستجو در مدیسا
          </h1>
          <p className="font-body text-body-md text-on-surface-muted">
            نام محصول، دسته‌بندی یا ویژگی مورد نظرت را جستجو کن.
          </p>
        </header>

        <div className="mt-gutter-md">
          <SearchForm
            key={urlQuery}
            initialQuery={urlQuery}
            onSubmit={handleSearch}
            onClear={clearSearch}
            recentSearches={recentSearches}
            suggestions={suggestedSearches}
          />
        </div>
      </div>

      <div className="mt-gutter-xl flex flex-col gap-gutter-md">
        {urlQuery ? (
          <div className="flex flex-col gap-gutter-xs border-b border-outline-variant pb-gutter-sm sm:flex-row sm:items-end sm:justify-between">
            <h2 className="break-words font-title text-title-lg text-on-surface">
              نتایج جستجو برای «{urlQuery}»
            </h2>
            <p
              className="font-label text-label-md text-on-surface-muted"
              aria-live="polite"
            >
              {resultSummary}
            </p>
          </div>
        ) : null}

        <SearchResults
          state={searchState}
          query={urlQuery}
          onClearSearch={clearSearch}
        />
      </div>
    </section>
  )
}
