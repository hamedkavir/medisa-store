import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { formatNumberFa } from '@/shared/lib/format'
import { calculateCartTotals } from './cart-calculations'
import { CartEmptyState } from './components/CartEmptyState'
import { CartErrorState } from './components/CartErrorState'
import { CartItemRow } from './components/CartItemRow'
import { CartSkeleton } from './components/CartSkeleton'
import { CartSummary } from './components/CartSummary'
import { CartUnavailableState } from './components/CartUnavailableState'
import { MobileCheckoutBar } from './components/MobileCheckoutBar'
import type { CartItem, CartItemActions, CartLoadState } from './types'
import { getCart, updateCartItem, removeCartItem, type CartPayload } from '@/shared/lib/storefront-api'
import { ApiError } from '@/shared/lib/api'
import { useToast } from '@/shared/ui/Toast'
import { notifyCartUpdated } from './cart-count-context'

function mapCart(payload: CartPayload): CartItem[] {
  return payload.items.map((item) => ({ id: item.id, variantId: item.variant_id, quantity: item.quantity, maxQuantity: item.available_quantity, unitPriceToman: item.unit_price_toman, lineTotalToman: item.line_total_toman, selectedSize: item.variant_name || undefined, product: { id: item.product_id, slug: item.product_slug, title: item.product_name, price: item.unit_price_toman, image: item.image, isAvailable: item.available_quantity > 0 } }))
}

function getCartCountLabel(state: CartLoadState): string | null {
  switch (state.status) {
    case 'success':
      return `${formatNumberFa(calculateCartTotals(state.items).itemCount)} کالا`
    case 'loading':
      return 'در حال بارگذاری…'
    default:
      return null
  }
}

interface CartStateContentProps extends CartItemActions {
  state: CartLoadState
  onCheckout?: () => void
}

function CartStateContent({
  state,
  onQuantityChange,
  onRemove,
  onCheckout,
}: CartStateContentProps) {
  if (state.status === 'loading') {
    return <CartSkeleton />
  }

  if (state.status === 'error') {
    return <CartErrorState />
  }

  if (state.status === 'unavailable') {
    return <CartUnavailableState />
  }

  if (state.items.length === 0) {
    return <CartEmptyState />
  }

  const hasItemActions = Boolean(onQuantityChange || onRemove)

  return (
    <div className="mt-gutter-lg flex flex-col gap-gutter-md">
      {!hasItemActions ? (
        <p className="font-body text-body-sm text-on-surface-muted">
          مدیریت تعداد و حذف کالاها پس از اتصال سبد خرید فعال می‌شود.
        </p>
      ) : null}

      <div className="grid gap-gutter-xl lg:grid-cols-12 lg:items-start">
        <div className="flex flex-col gap-gutter-md lg:col-span-8">
          {state.items.map((item: CartItem) => (
            <CartItemRow
              key={item.id}
              item={item}
              onQuantityChange={
                onQuantityChange
                  ? (nextQuantity) => onQuantityChange(item, nextQuantity)
                  : undefined
              }
              onRemove={onRemove ? () => onRemove(item) : undefined}
            />
          ))}
        </div>

        <aside className="lg:col-span-4">
          <div className="lg:sticky lg:top-24">
            <CartSummary items={state.items} onCheckout={onCheckout} />
          </div>
        </aside>
      </div>

      <div className="h-20 lg:hidden" aria-hidden="true" />
      <MobileCheckoutBar items={state.items} onCheckout={onCheckout} />
    </div>
  )
}

export function CartPage() {
  const [cartState, setCartState] = useState<CartLoadState>({ status: 'loading' })
  const navigate = useNavigate()
  const { notify } = useToast()
  useEffect(() => { let active = true; getCart().then((payload) => { if (active) { setCartState({ status: 'success', items: mapCart(payload) }); notifyCartUpdated(payload) } }).catch((error: unknown) => { if (active) setCartState(error instanceof ApiError && error.status === 400 ? { status: 'unavailable' } : { status: 'error' }) }); return () => { active = false } }, [])
  async function changeQuantity(item: CartItem, quantity: number) {
    try { const payload = await updateCartItem(item.id, quantity); setCartState({ status: 'success', items: mapCart(payload) }); notifyCartUpdated(payload) }
    catch (error) { notify({ tone: 'error', title: 'تغییر تعداد انجام نشد', message: error instanceof ApiError ? error.message : 'دوباره تلاش کنید.' }); getCart().then((payload) => { setCartState({ status: 'success', items: mapCart(payload) }); notifyCartUpdated(payload) }).catch(() => setCartState({ status: 'error' })) }
  }
  async function removeItem(item: CartItem) {
    try { const payload = await removeCartItem(item.id); setCartState({ status: 'success', items: mapCart(payload) }); notifyCartUpdated(payload) }
    catch (error) { notify({ tone: 'error', title: 'حذف انجام نشد', message: error instanceof ApiError ? error.message : 'دوباره تلاش کنید.' }); getCart().then((payload) => { setCartState({ status: 'success', items: mapCart(payload) }); notifyCartUpdated(payload) }).catch(() => setCartState({ status: 'error' })) }
  }
  const countLabel = getCartCountLabel(cartState)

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
        <span className="text-on-surface">سبد خرید</span>
      </nav>

      <header className="mt-gutter-md flex flex-col gap-gutter-sm border-b border-outline-variant pb-gutter-md sm:flex-row sm:items-end sm:justify-between">
        <div className="flex flex-col gap-gutter-xs">
          <h1 className="font-headline text-headline-lg-mobile text-on-surface lg:text-headline-lg">
            سبد خرید شما
          </h1>
          <p className="max-w-prose font-body text-body-md text-on-surface-muted">
            قیمت و جمع سبد از فروشگاه دریافت می‌شود؛ موجودی هنگام ثبت سفارش دوباره بررسی خواهد شد.
          </p>
        </div>

        {countLabel ? (
          <p
            className="font-label text-label-md text-on-surface-muted tabular-nums"
            aria-live="polite"
          >
            {countLabel}
          </p>
        ) : null}
      </header>

      <CartStateContent state={cartState} onQuantityChange={(item, quantity) => void changeQuantity(item, quantity)} onRemove={(item) => void removeItem(item)} onCheckout={() => navigate('/checkout')} />
    </section>
  )
}
