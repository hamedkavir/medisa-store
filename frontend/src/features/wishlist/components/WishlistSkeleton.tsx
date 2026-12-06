import { ProductCardSkeleton } from '@/features/catalog/components/ProductCard'

export function WishlistSkeleton() {
  return (
    <div role="status" aria-live="polite" className="mt-gutter-lg">
      <span className="sr-only">در حال بارگذاری علاقه‌مندی‌ها…</span>

      <div
        aria-hidden="true"
        className="grid grid-cols-2 gap-gutter-sm sm:grid-cols-3 sm:gap-gutter-md xl:grid-cols-4"
      >
        {Array.from({ length: 8 }, (_, index) => (
          <div key={index} className="flex flex-col gap-gutter-xs">
            <ProductCardSkeleton />
            <div className="grid grid-cols-1 gap-gutter-xs lg:grid-cols-2">
              <div className="h-9 animate-pulse rounded-sm bg-surface-container" />
              <div className="h-9 animate-pulse rounded-sm bg-surface-container" />
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
