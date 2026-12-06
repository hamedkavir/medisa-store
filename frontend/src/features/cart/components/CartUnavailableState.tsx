import { ShoppingBag } from 'lucide-react'
import { Link } from 'react-router'
import { Icon } from '@/shared/ui/Icon'

const primaryLinkClasses =
  'inline-flex h-11 items-center justify-center rounded-sm bg-primary px-gutter-xl font-label text-label-lg text-on-primary transition-colors duration-state-change hover:opacity-90'

const secondaryLinkClasses =
  'inline-flex h-11 items-center justify-center rounded-sm border border-primary bg-surface-white px-gutter-lg font-label text-label-lg text-on-surface transition-colors duration-state-change hover:bg-surface-container'

export function CartUnavailableState() {
  return (
    <div className="mt-gutter-lg flex flex-col items-center justify-center gap-gutter-md border border-outline-variant bg-surface-white px-gutter-lg py-section text-center">
      <span className="inline-flex size-12 items-center justify-center rounded-full bg-dusty-pink-tint text-dusty-pink-deep">
        <Icon icon={ShoppingBag} size="lg" />
      </span>

      <div className="flex flex-col gap-gutter-xs">
        <h2 className="font-headline text-headline-md text-on-surface">
          سبد خرید در دسترس نیست
        </h2>
        <p className="mx-auto max-w-prose font-body text-body-md text-on-surface-muted">
          برای مشاهده سبد خرید باید فروشگاه به حساب کاربری متصل باشد. این
          قابلیت هنوز فعال نشده است.
        </p>
      </div>

      <div className="flex flex-wrap items-center justify-center gap-gutter-sm">
        <Link to="/login" className={primaryLinkClasses}>
          ورود به حساب
        </Link>
        <Link to="/catalog" className={secondaryLinkClasses}>
          مرور کاتالوگ
        </Link>
      </div>
    </div>
  )
}
