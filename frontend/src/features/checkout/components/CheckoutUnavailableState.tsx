import { CheckCircle2, CreditCard, LogIn, ShoppingBag } from 'lucide-react'
import { Link } from 'react-router'
import { Icon } from '@/shared/ui/Icon'

const primaryLinkClasses =
  'inline-flex h-11 items-center justify-center rounded-sm bg-primary px-gutter-xl font-label text-label-lg text-on-primary transition-colors duration-state-change hover:opacity-90'

const secondaryLinkClasses =
  'inline-flex h-11 items-center justify-center rounded-sm border border-primary bg-surface-white px-gutter-lg font-label text-label-lg text-on-surface transition-colors duration-state-change hover:bg-surface-container'

const textLinkClasses =
  'font-label text-label-md text-on-surface-muted underline-offset-4 transition-colors duration-state-change hover:text-on-surface hover:underline'

export function CheckoutUnavailableState() {
  return (
    <div className="mt-gutter-lg flex flex-col items-center justify-center gap-gutter-md border border-outline-variant bg-surface-white px-gutter-lg py-section text-center">
      <span className="inline-flex size-12 items-center justify-center rounded-full bg-dusty-pink-tint text-dusty-pink-deep">
        <Icon icon={CreditCard} size="lg" />
      </span>

      <div className="flex flex-col gap-gutter-xs">
        <h2 className="font-headline text-headline-md text-on-surface">
          تکمیل خرید هنوز در دسترس نیست
        </h2>
        <p className="mx-auto max-w-prose font-body text-body-md text-on-surface-muted">
          برای فعال شدن این مرحله، سبد خرید باید دارای کالا باشد و حساب کاربری
          به فروشگاه متصل شود.
        </p>
      </div>

      <ul className="flex w-full max-w-md flex-col gap-gutter-sm text-start">
        <li className="flex items-center gap-gutter-sm border border-outline-variant bg-surface-container p-gutter-sm font-body text-body-sm text-on-surface">
          <Icon icon={ShoppingBag} size="sm" className="text-on-surface-muted" />
          سبد خرید دارای کالا
          <Link to="/cart" className="ms-auto font-label text-label-md text-dusty-pink-deep hover:underline">
            رفتن به سبد
          </Link>
        </li>
        <li className="flex items-center gap-gutter-sm border border-outline-variant bg-surface-container p-gutter-sm font-body text-body-sm text-on-surface">
          <Icon icon={LogIn} size="sm" className="text-on-surface-muted" />
          ورود به حساب کاربری
          <Link to="/login" className="ms-auto font-label text-label-md text-dusty-pink-deep hover:underline">
            ورود
          </Link>
        </li>
        <li className="flex items-center gap-gutter-sm border border-outline-variant bg-surface-container p-gutter-sm font-body text-body-sm text-on-surface">
          <Icon icon={CheckCircle2} size="sm" className="text-on-surface-muted" />
          اتصال سرویس پرداخت
          <span className="ms-auto font-label text-label-md text-on-surface-muted">
            هنوز فعال نشده
          </span>
        </li>
      </ul>

      <div className="flex flex-wrap items-center justify-center gap-gutter-sm">
        <Link to="/cart" className={primaryLinkClasses}>
          بازگشت به سبد خرید
        </Link>
        <Link to="/login" className={secondaryLinkClasses}>
          ورود به حساب
        </Link>
      </div>

      <Link to="/catalog" className={textLinkClasses}>
        مرور کاتالوگ
      </Link>
    </div>
  )
}
