import { Link } from 'react-router'
import { formatNumberFa } from '@/shared/lib/format'
import { WishlistEmptyState } from './components/WishlistEmptyState'
import { WishlistErrorState } from './components/WishlistErrorState'
import { WishlistGrid } from './components/WishlistGrid'
import { WishlistSkeleton } from './components/WishlistSkeleton'
import { WishlistUnavailableState } from './components/WishlistUnavailableState'
import type { WishlistItem, WishlistLoadState } from './types'

const wishlistState: WishlistLoadState = { status: 'success', items: [] }

interface WishlistStateContentProps {
  state: WishlistLoadState
  onRemove?: (item: WishlistItem) => void
  onMoveToCart?: (item: WishlistItem) => void
}

function WishlistStateContent({
  state,
  onRemove,
  onMoveToCart,
}: WishlistStateContentProps) {
  if (state.status === 'loading') {
    return <WishlistSkeleton />
  }

  if (state.status === 'error') {
    return <WishlistErrorState />
  }

  if (state.status === 'unavailable') {
    return <WishlistUnavailableState />
  }

  if (state.items.length === 0) {
    return <WishlistEmptyState />
  }

  const hasItemActions = Boolean(onRemove || onMoveToCart)

  return (
    <div className="mt-gutter-lg flex flex-col gap-gutter-md">
      <div className="flex flex-col gap-gutter-xs border-y border-outline-variant py-gutter-sm sm:flex-row sm:items-center sm:justify-between">
        <p className="font-label text-label-md text-on-surface-muted">
          {formatNumberFa(state.items.length)} محصول ذخیره‌شده
        </p>

        {!hasItemActions ? (
          <p className="font-body text-body-sm text-on-surface-muted">
            مدیریت علاقه‌مندی‌ها پس از اتصال حساب کاربری فعال می‌شود.
          </p>
        ) : null}
      </div>

      <WishlistGrid
        items={state.items}
        onRemove={onRemove}
        onMoveToCart={onMoveToCart}
      />
    </div>
  )
}

export function WishlistPage() {
  return (
    <section className="mx-auto w-full max-w-7xl px-page-margin-mobile py-section lg:px-page-margin">
      <nav
        aria-label="مسیر صفحه"
        className="flex flex-wrap items-center gap-gutter-xs font-label text-label-md text-on-surface-muted"
      >
        <Link
          to="/"
          className="transition-colors duration-state-change hover:text-on-surface"
        >
          خانه
        </Link>
        <span aria-hidden="true">/</span>
        <span className="text-on-surface">علاقه‌مندی‌ها</span>
      </nav>

      <header className="mt-gutter-md flex flex-col gap-gutter-sm">
        <h1 className="font-display text-display-lg-mobile text-on-surface text-balance lg:text-display-lg">
          علاقه‌مندی‌های من
        </h1>
        <p className="max-w-prose font-body text-body-lg text-on-surface-muted text-pretty">
          محصولات موردعلاقه‌ات پس از اتصال حساب کاربری در این بخش نمایش داده
          می‌شوند. تا آن زمان می‌توانی کاتالوگ را مرور کنی.
        </p>
      </header>

      <WishlistStateContent state={wishlistState} />
    </section>
  )
}
