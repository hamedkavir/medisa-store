export function CartSkeleton() {
  return (
    <div role="status" aria-live="polite" className="mt-gutter-lg">
      <span className="sr-only">در حال بارگذاری سبد خرید…</span>

      <div
        aria-hidden="true"
        className="grid gap-gutter-xl lg:grid-cols-12 lg:items-start"
      >
        <div className="flex flex-col gap-gutter-md lg:col-span-8">
          {Array.from({ length: 2 }, (_, index) => (
            <div
              key={index}
              className="flex flex-col gap-gutter-md rounded-sm border border-outline-variant bg-surface-white p-gutter-md sm:flex-row sm:items-center sm:justify-between lg:p-gutter-lg"
            >
              <div className="flex items-start gap-gutter-md">
                <div className="aspect-[3/4] w-20 animate-pulse rounded-sm bg-surface-container sm:w-24" />
                <div className="flex flex-col gap-gutter-sm">
                  <div className="h-5 w-40 animate-pulse rounded-sm bg-surface-container-high" />
                  <div className="h-3 w-24 animate-pulse rounded-sm bg-surface-container" />
                  <div className="h-4 w-28 animate-pulse rounded-sm bg-surface-container" />
                </div>
              </div>

              <div className="flex items-center gap-gutter-md">
                <div className="h-12 w-36 animate-pulse rounded-sm bg-surface-container" />
                <div className="h-8 w-16 animate-pulse rounded-sm bg-surface-container" />
              </div>
            </div>
          ))}
        </div>

        <div className="lg:col-span-4">
          <div className="flex flex-col gap-gutter-md rounded-sm border border-outline-variant bg-surface-white p-gutter-lg">
            <div className="h-6 w-1/2 animate-pulse rounded-sm bg-surface-container-high" />
            <div className="h-4 w-full animate-pulse rounded-sm bg-surface-container" />
            <div className="h-4 w-3/4 animate-pulse rounded-sm bg-surface-container" />
            <div className="h-12 w-full animate-pulse rounded-sm bg-surface-container" />
          </div>
        </div>
      </div>
    </div>
  )
}
