import { AlertCircle, SearchX } from 'lucide-react'
import { Link } from 'react-router'
import { Button } from '@/shared/ui/Button'
import { Icon } from '@/shared/ui/Icon'
import type { CatalogLoadState } from '../types'
import { ProductCard, ProductCardSkeleton } from './ProductCard'

export interface CatalogResultsProps {
  state: CatalogLoadState
  hasActiveFilters: boolean
  onClearFilters: () => void
  onRetry?: () => void
}

const secondaryLinkClasses =
  'inline-flex h-12 items-center justify-center border border-primary bg-transparent px-gutter-lg font-label text-label-lg text-on-surface transition-colors duration-200 hover:bg-primary hover:text-on-primary'

function ProductGridSkeleton() {
  return (
    <div role="status" aria-live="polite">
      <span className="sr-only">در حال بارگذاری محصولات…</span>
      <div
        aria-hidden="true"
        className="grid grid-cols-2 gap-x-gutter-sm gap-y-gutter-md sm:gap-x-gutter-md md:grid-cols-3 lg:grid-cols-4 lg:gap-y-gutter-lg"
      >
        {Array.from({ length: 6 }, (_, index) => (
          <ProductCardSkeleton key={index} />
        ))}
      </div>
    </div>
  )
}

export function CatalogResults({
  state,
  hasActiveFilters,
  onClearFilters,
  onRetry,
}: CatalogResultsProps) {
  if (state.status === 'loading') {
    return <ProductGridSkeleton />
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
            خطا در دریافت محصولات
          </h2>
          <p className="mx-auto max-w-prose font-body text-body-md text-on-surface-muted">
            دریافت فهرست محصولات انجام نشد. لطفاً دوباره تلاش کنید.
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
          <h2 className="font-headline text-headline-md text-on-surface">
            {hasActiveFilters ? 'محصولی با این فیلترها پیدا نشد' : 'محصولی برای نمایش وجود ندارد'}
          </h2>
          <p className="mx-auto max-w-prose font-body text-body-md text-on-surface-muted">
            {hasActiveFilters
              ? 'فیلترها را تغییر دهید یا پاک کنید تا نتیجه‌های بیشتری ببینید.'
              : 'در حال حاضر محصولی در این فهرست وجود ندارد.'}
          </p>
        </div>

        {hasActiveFilters ? (
          <Button onClick={onClearFilters}>پاک کردن فیلترها</Button>
        ) : (
          <Link to="/" className={secondaryLinkClasses}>
            بازگشت به خانه
          </Link>
        )}
      </div>
    )
  }

  return (
    <div className="grid grid-cols-2 gap-x-gutter-sm gap-y-gutter-md sm:gap-x-gutter-md md:grid-cols-3 lg:grid-cols-4 lg:gap-y-gutter-lg">
      {state.products.map((product) => (
        <ProductCard key={product.id} product={product} />
      ))}
    </div>
  )
}
