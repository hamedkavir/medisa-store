export function ProductDetailSkeleton() {
  return (
    <div role="status" aria-live="polite" className="mt-gutter-lg">
      <span className="sr-only">در حال بارگذاری محصول…</span>

      <div
        aria-hidden="true"
        className="grid gap-gutter-xl lg:grid-cols-12 lg:items-start"
      >
        <div className="lg:col-span-7">
          <div className="flex flex-col-reverse gap-gutter-sm lg:flex-row lg:gap-gutter-md">
            <div className="flex gap-gutter-sm lg:w-20 lg:flex-col">
              {Array.from({ length: 3 }, (_, index) => (
                <div
                  key={index}
                  className="aspect-[3/4] w-16 shrink-0 animate-pulse rounded-sm bg-surface-container lg:w-full"
                />
              ))}
            </div>
            <div className="aspect-[3/4] flex-1 animate-pulse rounded-sm border border-outline-variant bg-surface-container" />
          </div>
        </div>

        <div className="lg:col-span-5">
          <div className="flex flex-col gap-gutter-lg rounded-sm border border-outline-variant bg-surface-white p-gutter-lg lg:p-gutter-xl">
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
