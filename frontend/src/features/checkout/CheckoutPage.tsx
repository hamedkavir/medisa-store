import { Link } from 'react-router'
import { CheckoutErrorState } from './components/CheckoutErrorState'
import { CheckoutSkeleton } from './components/CheckoutSkeleton'
import { CheckoutUnavailableState } from './components/CheckoutUnavailableState'
import { CheckoutView } from './components/CheckoutView'
import type { CheckoutLoadState } from './types'

const checkoutState: CheckoutLoadState = { status: 'unavailable' }

function CheckoutStateContent({ state }: { state: CheckoutLoadState }) {
  if (state.status === 'loading') {
    return <CheckoutSkeleton />
  }

  if (state.status === 'error') {
    return <CheckoutErrorState />
  }

  if (state.status === 'unavailable') {
    return <CheckoutUnavailableState />
  }

  return <CheckoutView data={state.data} />
}

export function CheckoutPage() {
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
        <Link
          to="/cart"
          className="transition-colors duration-state-change hover:text-on-surface"
        >
          سبد خرید
        </Link>
        <span aria-hidden="true">/</span>
        <span className="text-on-surface">تکمیل خرید</span>
      </nav>

      <header className="mt-gutter-md flex flex-col gap-gutter-sm">
        <h1 className="font-headline text-headline-lg-mobile text-on-surface text-balance lg:text-headline-lg">
          تکمیل خرید
        </h1>
        <p className="max-w-prose font-body text-body-md text-on-surface-muted text-pretty">
          ثبت آدرس، انتخاب روش ارسال و پرداخت در این بخش انجام می‌شود. برای فعال
          شدن این مرحله، سبد خرید و حساب کاربری لازم است.
        </p>
      </header>

      <CheckoutStateContent state={checkoutState} />
    </section>
  )
}
