import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { formatNumberFa } from '@/shared/lib/format'
import { SearchForm } from './components/SearchForm'
import { SearchResults } from './components/SearchResults'
import type { SearchLoadState } from './types'
import { listProductsPage } from '@/shared/lib/storefront-api'
import { api } from '@/shared/lib/api'

function getResultSummary(state: SearchLoadState): string | null {
  switch (state.status) {
    case 'success':
      return `${formatNumberFa(state.total ?? state.products.length)} نتیجه`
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
  const [suggestedSearches, setSuggestedSearches] = useState<string[]>([])
  const [searchResult, setSearchResult] = useState<{ query: string; state: SearchLoadState }>({ query: '', state: { status: 'idle' } })

  const urlQuery = searchParams.get('q')?.trim() ?? ''
  useEffect(() => {
    let active = true
    api<Array<{ name: string }>>('/catalog/categories/', { guest: false })
      .then((categories) => { if (active) setSuggestedSearches(categories.map((category) => category.name)) })
      .catch(() => { if (active) setSuggestedSearches([]) })
    return () => { active = false }
  }, [])
  useEffect(() => {
    if (!urlQuery) return
    let active = true
    const params = new URLSearchParams({ search: urlQuery })
    if (searchParams.get('page')) params.set('page', searchParams.get('page') as string)
    listProductsPage(params).then((page) => { if (active) setSearchResult({ query: urlQuery, state: { status: 'success', ...page } }) }).catch(() => { if (active) setSearchResult({ query: urlQuery, state: { status: 'error' } }) })
    return () => { active = false }
  }, [urlQuery, searchParams])
  const searchState: SearchLoadState = !urlQuery ? { status: 'idle' } : searchResult.query === urlQuery ? searchResult.state : { status: 'loading' }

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
    next.delete('page')
    setSearchParams(next)
  }

  function clearSearch() {
    const next = new URLSearchParams(searchParams)
    next.delete('q')
    next.delete('page')
    setSearchParams(next)
  }

  return (
    <section className="container-editorial page-shell">
      <nav aria-label="مسیر صفحه" className="breadcrumb">
        <Link
          to="/"
          className="transition-colors duration-state-change hover:text-on-surface"
        >
          خانه
        </Link>
        <span aria-hidden="true">/</span>
        <span className="text-on-surface">جستجو</span>
      </nav>

      <div className="page-header mt-gutter-md bg-surface-container-low p-gutter-lg lg:p-gutter-xl">
        <header className="flex flex-col gap-gutter-xs">
          <span className="eyebrow">SEARCH / MEDISA</span>
          <h1 className="editorial-title text-headline-lg-mobile text-on-surface lg:text-headline-lg">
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
        {searchState.status === 'success' && (searchState.nextPage || searchState.previousPage) ? <nav aria-label="صفحه‌های جستجو" className="flex items-center justify-center gap-gutter-md"><button type="button" disabled={!searchState.previousPage} onClick={() => { const next = new URLSearchParams(searchParams); if (searchState.previousPage === 1) next.delete('page'); else if (searchState.previousPage) next.set('page', String(searchState.previousPage)); setSearchParams(next) }} className="rounded-sm border border-outline-variant px-gutter-md py-gutter-sm disabled:opacity-40">صفحه قبل</button><span className="font-label text-label-sm">صفحه {formatNumberFa(Number(searchParams.get('page') ?? 1))}</span><button type="button" disabled={!searchState.nextPage} onClick={() => { const next = new URLSearchParams(searchParams); if (searchState.nextPage) next.set('page', String(searchState.nextPage)); setSearchParams(next) }} className="rounded-sm border border-outline-variant px-gutter-md py-gutter-sm disabled:opacity-40">صفحه بعد</button></nav> : null}
      </div>
    </section>
  )
}
