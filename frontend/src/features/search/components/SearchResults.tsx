import { AlertCircle, Search, SearchX } from 'lucide-react'
import { Link } from 'react-router'
import {
  ProductCard,
  ProductCardSkeleton,
} from '@/features/catalog/components/ProductCard'
import { Button } from '@/shared/ui/Button'
import { Icon } from '@/shared/ui/Icon'
import type { SearchLoadState } from '../types'

export interface SearchResultsProps {
  state: SearchLoadState
  query: string
  onClearSearch: () => void
  onRetry?: () => void
}

const secondaryLinkClasses =
  'inline-flex h-11 items-center justify-center rounded-sm border border-primary bg-surface-white px-gutter-lg font-label text-label-lg text-on-surface transition-colors duration-state-change hover:bg-surface-container'

function SearchResultsSkeleton() {
  return (
    <div role="status" aria-live="polite">
      <span className="sr-only">در حال جستجو…</span>
      <div
        aria-hidden="true"
        className="grid grid-cols-2 gap-x-gutter-sm gap-y-gutter-md sm:grid-cols-3 sm:gap-x-gutter-md lg:grid-cols-4 lg:gap-y-gutter-lg"
      >
        {Array.from({ length: 8 }, (_, index) => (
          <ProductCardSkeleton key={index} />
        ))}
      </div>
    </div>
  )
}

export function SearchResults({
  state,
  query,
  onClearSearch,
  onRetry,
}: SearchResultsProps) {
  if (state.status === 'idle') {
    return (
      <div className="flex flex-col items-center justify-center gap-gutter-md border border-outline-variant bg-surface-white px-gutter-lg py-section text-center">
        <span className="inline-flex size-12 items-center justify-center rounded-full bg-soft-sage-tint text-soft-sage-deep">
          <Icon icon={Search} size="lg" />
        </span>

        <div className="flex flex-col gap-gutter-xs">
          <h2 className="font-headline text-headline-md text-on-surface">
            چه چیزی دنبالش هستی؟
          </h2>
          <p className="mx-auto max-w-prose font-body text-body-md text-on-surface-muted">
            نام محصول، دسته‌بندی یا ویژگی مورد نظرت را در کادر بالا بنویس.
          </p>
        </div>

        <Link to="/catalog" className={secondaryLinkClasses}>
          مرور کاتالوگ
        </Link>
      </div>
    )
  }

  if (state.status === 'loading') {
    return <SearchResultsSkeleton />
  }

  if (state.status === 'error') {
    return (
      <div
        role="alert"
        className="flex flex-col items-center justify-center gap-gutter-md border border-outline-variant bg-surface-white px-gutter-lg py-section text-center"
      >
        <span className="inline-flex size-12 items-center justify-center rounded-full bg-dusty-pink-tint text-dusty-pink-deep">
          <Icon icon={AlertCircle} size="lg" />
        </span>

        <div className="flex flex-col gap-gutter-xs">
          <h2 className="font-headline text-headline-md text-on-surface">
            خطا در جستجو
          </h2>
          <p className="mx-auto max-w-prose font-body text-body-md text-on-surface-muted">
            جستجو انجام نشد. لطفاً دوباره تلاش کنید.
          </p>
        </div>

        <Button onClick={onRetry ?? (() => window.location.reload())}>
          تلاش دوباره
        </Button>
      </div>
    )
  }

  if (state.products.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center gap-gutter-md border border-outline-variant bg-surface-white px-gutter-lg py-section text-center">
        <span className="inline-flex size-12 items-center justify-center rounded-full bg-soft-sage-tint text-soft-sage-deep">
          <Icon icon={SearchX} size="lg" />
        </span>

        <div className="flex flex-col gap-gutter-xs">
          <h2 className="break-words font-headline text-headline-md text-on-surface">
            {query
              ? `نتیجه‌ای برای «${query}» پیدا نشد`
              : 'نتیجه‌ای پیدا نشد'}
          </h2>
          <p className="mx-auto max-w-prose font-body text-body-md text-on-surface-muted">
            در حال حاضر محصولی برای نمایش در نتایج جستجو وجود ندارد. می‌توانی
            عبارت دیگری امتحان کنی یا کاتالوگ را مرور کنی.
          </p>
        </div>

        <div className="flex flex-wrap justify-center gap-gutter-sm">
          <Button onClick={onClearSearch}>پاک کردن جستجو</Button>
          <Link to="/catalog" className={secondaryLinkClasses}>
            مرور کاتالوگ
          </Link>
        </div>
      </div>
    )
  }

  return (
    <div className="grid grid-cols-2 gap-x-gutter-sm gap-y-gutter-md sm:grid-cols-3 sm:gap-x-gutter-md lg:grid-cols-4 lg:gap-y-gutter-lg">
      {state.products.map((product) => (
        <ProductCard key={product.id} product={product} />
      ))}
    </div>
  )
}
