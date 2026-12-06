export function AccountSkeleton() {
  return (
    <div role="status" aria-live="polite" className="mt-gutter-lg">
      <span className="sr-only">در حال بارگذاری اطلاعات حساب…</span>

      <div
        aria-hidden="true"
        className="flex flex-col gap-gutter-lg"
      >
        <div className="flex flex-col gap-gutter-md rounded-sm border border-outline-variant bg-surface-white p-gutter-lg lg:p-gutter-xl">
          <div className="h-6 w-1/3 animate-pulse rounded-sm bg-surface-container-high" />
          <div className="flex items-center gap-gutter-md">
            <div className="size-14 animate-pulse rounded-full bg-surface-container" />
            <div className="flex flex-col gap-gutter-sm">
              <div className="h-5 w-40 animate-pulse rounded-sm bg-surface-container-high" />
              <div className="h-4 w-28 animate-pulse rounded-sm bg-surface-container" />
            </div>
          </div>
        </div>

        <div className="grid gap-gutter-md sm:grid-cols-2">
          {Array.from({ length: 4 }, (_, index) => (
            <div
              key={index}
              className="h-32 animate-pulse rounded-sm border border-outline-variant bg-surface-white"
            />
          ))}
        </div>
      </div>
    </div>
  )
}
