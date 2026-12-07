import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { formatNumberFa } from '@/shared/lib/format'
import { WishlistEmptyState } from './components/WishlistEmptyState'
import { WishlistErrorState } from './components/WishlistErrorState'
import { WishlistGrid } from './components/WishlistGrid'
import { WishlistSkeleton } from './components/WishlistSkeleton'
import { WishlistUnavailableState } from './components/WishlistUnavailableState'
import type { WishlistItem, WishlistLoadState } from './types'
import { addToCart, getProduct, getWishlist, mapProduct, removeWishlistItem } from '@/shared/lib/storefront-api'
import { ApiError } from '@/shared/lib/api'
import { useToast } from '@/shared/ui/Toast'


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
  const [wishlistState, setWishlistState] = useState<WishlistLoadState>({ status: 'loading' })
  const { notify } = useToast()
  useEffect(() => { let active = true; getWishlist().then((data) => { if (active) setWishlistState({ status: 'success', items: data.items.map((item) => ({ id: item.id, product: mapProduct(item.product) })) }) }).catch(() => { if (active) setWishlistState({ status: 'error' }) }); return () => { active = false } }, [])
  async function remove(item: WishlistItem) {
    try { await removeWishlistItem(item.id); setWishlistState((state) => state.status === 'success' ? { status: 'success', items: state.items.filter((entry) => entry.id !== item.id) } : state) }
    catch { notify({ tone: 'error', title: 'حذف انجام نشد', message: 'دوباره تلاش کنید.' }) }
  }
  async function moveToCart(item: WishlistItem) {
    const product = await getProduct(item.product.slug).catch(() => null)
    const variant = product?.variants.find((entry) => entry.available_quantity > 0)
    if (!variant) { notify({ tone: 'info', title: 'ناموجود', message: 'مدل قابل‌فروشی برای این کالا در دسترس نیست.' }); return }
    try { await addToCart(variant.id, 1); notify({ tone: 'success', title: 'به سبد اضافه شد', message: 'یک عدد از اولین مدل موجود افزوده شد.' }) }
    catch (error) { notify({ tone: 'error', title: 'افزودن انجام نشد', message: error instanceof ApiError ? error.message : 'دوباره تلاش کنید.' }) }
  }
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
          موارد ذخیره‌شده برای نشست مهمان در این دستگاه نگه داشته می‌شوند و پس از
          ورود می‌توانند با علاقه‌مندی‌های حساب شما ادغام شوند.
        </p>
      </header>

      <WishlistStateContent state={wishlistState} onRemove={(item) => void remove(item)} onMoveToCart={(item) => void moveToCart(item)} />
    </section>
  )
}
