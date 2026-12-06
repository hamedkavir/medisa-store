export function CheckoutSkeleton() {
  return (
    <div role="status" aria-live="polite" className="mt-gutter-lg">
      <span className="sr-only">در حال بارگذاری اطلاعات تکمیل خرید…</span>

      <div aria-hidden="true" className="flex flex-col gap-gutter-lg">
        <div className="h-16 animate-pulse rounded-sm border border-outline-variant bg-surface-white" />

        <div className="grid gap-gutter-xl lg:grid-cols-12 lg:items-start">
          <div className="flex flex-col gap-gutter-xl lg:col-span-8">
            <div className="flex flex-col gap-gutter-md rounded-sm border border-outline-variant bg-surface-white p-gutter-lg">
              <div className="h-6 w-1/3 animate-pulse rounded-sm bg-surface-container-high" />
              <div className="grid gap-gutter-md sm:grid-cols-2">
                <div className="h-11 animate-pulse rounded-sm bg-surface-container" />
                <div className="h-11 animate-pulse rounded-sm bg-surface-container" />
                <div className="h-11 animate-pulse rounded-sm bg-surface-container" />
                <div className="h-11 animate-pulse rounded-sm bg-surface-container" />
              </div>
              <div className="h-12 w-full animate-pulse rounded-sm bg-surface-container" />
            </div>

            <div className="h-32 animate-pulse rounded-sm border border-outline-variant bg-surface-white" />
            <div className="h-32 animate-pulse rounded-sm border border-outline-variant bg-surface-white" />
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
    </div>
  )
}
