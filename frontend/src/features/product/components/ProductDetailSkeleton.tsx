export function ProductDetailSkeleton() {
  return (
      <div role="status" aria-live="polite" className="mt-gutter-md">
      <span className="sr-only">در حال بارگذاری محصول…</span>

      <div
        aria-hidden="true"
        className="mx-auto grid max-w-[69rem] gap-gutter-lg md:grid-cols-[minmax(18rem,0.9fr)_minmax(0,1.1fr)] md:items-start lg:grid-cols-[minmax(21rem,0.9fr)_minmax(0,1.15fr)]"
      >
        <div className="order-1 md:order-2">
          <div className="mx-auto flex max-w-[474px] flex-col-reverse gap-gutter-sm lg:flex-row-reverse lg:gap-gutter-md">
            <div className="flex gap-gutter-sm lg:w-20 lg:flex-col">
              {Array.from({ length: 3 }, (_, index) => (
                <div
                  key={index}
                  className="aspect-[4/5] w-16 shrink-0 animate-pulse rounded-sm bg-surface-container lg:w-full"
                />
              ))}
            </div>
            <div className="aspect-[4/5] flex-1 animate-pulse rounded-sm border border-outline-variant bg-surface-container" />
          </div>
        </div>

        <div className="order-2 md:order-1">
          <div className="flex flex-col gap-gutter-md">
            <div className="h-6 w-1/3 animate-pulse rounded-sm bg-surface-container-high" />
            <div className="h-8 w-3/4 animate-pulse rounded-sm bg-surface-container-high" />
            <div className="h-4 w-1/2 animate-pulse rounded-sm bg-surface-container" />
            <div className="h-12 w-full animate-pulse rounded-sm bg-surface-container" />
            <div className="h-12 w-full animate-pulse rounded-sm bg-surface-container" />
          </div>
        </div>
      </div>
    </div>
  )
}
