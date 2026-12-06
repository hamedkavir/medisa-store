import { Link } from 'react-router'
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

const cartState: CartLoadState = { status: 'success', items: [] }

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
            اقلام انتخابی‌ات پس از اتصال فروشگاه در این بخش نمایش داده می‌شوند.
            تا آن زمان می‌توانی کاتالوگ را مرور کنی.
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

      <CartStateContent state={cartState} />
    </section>
  )
}
