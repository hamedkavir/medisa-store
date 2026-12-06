import { useState } from 'react'
import type { FormEvent } from 'react'
import { ArrowLeft, History, Search, Sparkles, X } from 'lucide-react'
import { Link } from 'react-router'
import { Button } from '@/shared/ui/Button'
import { Icon } from '@/shared/ui/Icon'

export interface SearchFormProps {
  initialQuery: string
  onSubmit: (value: string) => void
  onClear: () => void
  recentSearches: string[]
  suggestions: string[]
}

export function SearchForm({
  initialQuery,
  onSubmit,
  onClear,
  recentSearches,
  suggestions,
}: SearchFormProps) {
  const [query, setQuery] = useState(initialQuery)
  const terms = recentSearches.length > 0 ? recentSearches : suggestions

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const trimmedQuery = query.trim()
    setQuery(trimmedQuery)
    onSubmit(trimmedQuery)
  }

  function handleClear() {
    setQuery('')
    onClear()
  }

  function applyTerm(term: string) {
    setQuery(term)
    onSubmit(term)
  }

  return (
    <div className="flex flex-col gap-gutter-md">
      <form
        role="search"
        aria-label="جستجوی محصولات"
        onSubmit={handleSubmit}
        className="flex flex-col gap-gutter-sm sm:flex-row sm:items-center"
      >
        <div className="relative flex-1">
          <Icon
            icon={Search}
            size="md"
            className="pointer-events-none absolute start-gutter-md top-1/2 -translate-y-1/2 text-on-surface-muted"
          />

          <input
            type="text"
            inputMode="search"
            enterKeyHint="search"
            autoComplete="off"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            aria-label="عبارت جستجو"
            placeholder="نام محصول، دسته‌بندی یا رنگ را جستجو کنید..."
            className="w-full rounded-sm border border-outline-variant bg-surface-container py-gutter-md pe-12 ps-12 font-body text-body-lg text-on-surface transition-colors duration-state-change placeholder:text-outline focus:border-primary focus:outline-none focus-visible:ring-1 focus-visible:ring-primary"
          />

          {query.length > 0 ? (
            <button
              type="button"
              onClick={handleClear}
              aria-label="پاک کردن جستجو"
              className="absolute end-gutter-sm top-1/2 inline-flex size-8 -translate-y-1/2 items-center justify-center rounded-full text-on-surface-muted transition-colors duration-state-change hover:bg-surface-white hover:text-on-surface"
            >
              <Icon icon={X} size="sm" />
            </button>
          ) : null}
        </div>

        <Button
          type="submit"
          size="lg"
          leadingIcon={<Icon icon={Search} size="sm" />}
          className="sm:w-auto"
        >
          جستجو
        </Button>
      </form>

      <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
        <div className="flex flex-wrap items-center gap-gutter-sm">
          <span className="inline-flex items-center gap-gutter-xs font-label text-label-md text-on-surface-muted">
            <Icon
              icon={recentSearches.length > 0 ? History : Sparkles}
              size="sm"
            />
            {recentSearches.length > 0
              ? 'جستجوهای اخیر:'
              : 'جستجوهای پیشنهادی:'}
          </span>

          {terms.map((term) => (
            <button
              key={term}
              type="button"
              onClick={() => applyTerm(term)}
              className="rounded-sm border border-outline-variant bg-surface-container px-gutter-sm py-gutter-xs font-label text-label-md text-on-surface transition-colors duration-state-change hover:border-primary"
            >
              {term}
            </button>
          ))}
        </div>

        <Link
          to="/catalog"
          className="inline-flex items-center gap-gutter-xs font-label text-label-md text-on-surface-muted transition-colors duration-state-change hover:text-on-surface"
        >
          مرور کاتالوگ
          <Icon icon={ArrowLeft} size="sm" />
        </Link>
      </div>
    </div>
  )
}
