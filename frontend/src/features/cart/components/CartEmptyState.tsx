import { ShoppingBag } from 'lucide-react'
import { Link } from 'react-router'
import { Icon } from '@/shared/ui/Icon'

const primaryLinkClasses =
  'inline-flex h-11 items-center justify-center rounded-sm bg-primary px-gutter-xl font-label text-label-lg text-on-primary transition-colors duration-state-change hover:opacity-90'

export function CartEmptyState() {
  return (
    <div className="mt-gutter-lg flex flex-col items-center justify-center gap-gutter-md border border-outline-variant bg-surface-white px-gutter-lg py-section text-center">
      <span className="inline-flex size-12 items-center justify-center rounded-full bg-soft-sage-tint text-soft-sage-deep">
        <Icon icon={ShoppingBag} size="lg" />
      </span>

      <div className="flex flex-col gap-gutter-xs">
        <h2 className="font-headline text-headline-md text-on-surface">
          سبد خرید شما خالی است
        </h2>
        <p className="mx-auto max-w-prose font-body text-body-md text-on-surface-muted">
          محصولات موردنظرت را از کاتالوگ انتخاب کن. افزودن به سبد خرید پس از
          اتصال فروشگاه فعال می‌شود.
        </p>
      </div>

      <Link to="/catalog" className={primaryLinkClasses}>
        مشاهده کاتالوگ
      </Link>
    </div>
  )
}
