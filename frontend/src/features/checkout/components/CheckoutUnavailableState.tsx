import { LogIn, ShoppingBag } from 'lucide-react'
import { Link } from 'react-router'
import { Icon } from '@/shared/ui/Icon'

const primaryLinkClasses =
  'inline-flex h-11 items-center justify-center rounded-sm bg-primary px-gutter-xl font-label text-label-lg text-on-primary transition-colors duration-state-change hover:opacity-90'

const secondaryLinkClasses =
  'inline-flex h-11 items-center justify-center rounded-sm border border-primary bg-surface-white px-gutter-lg font-label text-label-lg text-on-surface transition-colors duration-state-change hover:bg-surface-container'

const textLinkClasses =
  'font-label text-label-md text-on-surface-muted underline-offset-4 transition-colors duration-state-change hover:text-on-surface hover:underline'

export interface CheckoutUnavailableStateProps {
  reason?: 'sign-in' | 'empty-cart'
}

export function CheckoutUnavailableState({ reason = 'empty-cart' }: CheckoutUnavailableStateProps) {
  const requiresSignIn = reason === 'sign-in'
  return (
    <div className="mt-gutter-lg flex flex-col items-center justify-center gap-gutter-md rounded-sm border border-outline-variant bg-surface-white px-gutter-lg py-gutter-xl text-center">
      <span className="inline-flex size-12 items-center justify-center rounded-full bg-dusty-pink-tint text-dusty-pink-deep">
        <Icon icon={requiresSignIn ? LogIn : ShoppingBag} size="lg" />
      </span>

      <div className="flex flex-col gap-gutter-xs">
        <h2 className="font-headline text-headline-md text-on-surface">
          {requiresSignIn ? 'برای تکمیل خرید وارد شوید' : 'سبد خرید شما خالی است'}
        </h2>
        <p className="mx-auto max-w-prose font-body text-body-md text-on-surface-muted">
          {requiresSignIn
            ? 'برای انتخاب نشانی تحویل و ثبت سفارش، ابتدا وارد حساب کاربری مدیسا شوید.'
            : 'برای ادامه، محصولات موردنظر را از کاتالوگ به سبد خرید اضافه کنید.'}
        </p>
      </div>

      <ul className="flex w-full max-w-md flex-col gap-gutter-sm text-start">
        <li className="flex items-center gap-gutter-sm border border-outline-variant bg-surface-container p-gutter-sm font-body text-body-sm text-on-surface">
          <Icon icon={ShoppingBag} size="sm" className="text-on-surface-muted" />
          {requiresSignIn ? 'سبد خرید شما' : 'مرور محصولات'}
          <Link to={requiresSignIn ? '/cart' : '/catalog'} className="ms-auto font-label text-label-md text-dusty-pink-deep hover:underline">
            {requiresSignIn ? 'مشاهده سبد' : 'رفتن به کاتالوگ'}
          </Link>
        </li>
        {requiresSignIn ? <li className="flex items-center gap-gutter-sm border border-outline-variant bg-surface-container p-gutter-sm font-body text-body-sm text-on-surface"><Icon icon={LogIn} size="sm" className="text-on-surface-muted" />ورود به حساب کاربری<Link to="/login" className="ms-auto font-label text-label-md text-dusty-pink-deep hover:underline">ورود</Link></li> : null}
      </ul>

      <div className="flex flex-wrap items-center justify-center gap-gutter-sm">
        {requiresSignIn ? <Link to="/login" className={primaryLinkClasses}>ورود به حساب</Link> : <Link to="/catalog" className={primaryLinkClasses}>مرور کاتالوگ</Link>}
        <Link to="/cart" className={secondaryLinkClasses}>{requiresSignIn ? 'بازگشت به سبد خرید' : 'مشاهده سبد خرید'}</Link>
      </div>

      {requiresSignIn ? <Link to="/catalog" className={textLinkClasses}>مرور کاتالوگ</Link> : null}
    </div>
  )
}
