import { Heart } from 'lucide-react'
import { Link } from 'react-router'
import { Icon } from '@/shared/ui/Icon'

const primaryLinkClasses =
  'inline-flex h-11 items-center justify-center rounded-sm bg-primary px-gutter-xl font-label text-label-lg text-on-primary transition-colors duration-state-change hover:opacity-90'

export function WishlistEmptyState() {
  return (
    <div className="mt-gutter-lg flex flex-col items-center justify-center gap-gutter-md border border-outline-variant bg-surface-white px-gutter-lg py-section text-center">
      <span className="inline-flex size-12 items-center justify-center rounded-full bg-dusty-pink-tint text-dusty-pink-deep">
        <Icon icon={Heart} size="lg" />
      </span>

      <div className="flex flex-col gap-gutter-xs">
        <h2 className="font-headline text-headline-md text-on-surface">
          لیست علاقه‌مندی‌های شما خالی است
        </h2>
        <p className="mx-auto max-w-prose font-body text-body-md text-on-surface-muted">
          محصولات موردعلاقه‌ات را از کاتالوگ پیدا کن. ذخیره‌سازی علاقه‌مندی‌ها
          پس از اتصال حساب کاربری فعال می‌شود.
        </p>
      </div>

      <Link to="/catalog" className={primaryLinkClasses}>
        مرور کاتالوگ
      </Link>
    </div>
  )
}
