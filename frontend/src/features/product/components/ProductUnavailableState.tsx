import { PackageX } from 'lucide-react'
import { Link } from 'react-router'
import { Icon } from '@/shared/ui/Icon'

const primaryLinkClasses =
  'inline-flex h-11 items-center justify-center rounded-sm bg-primary px-gutter-xl font-label text-label-lg text-on-primary transition-colors duration-state-change hover:opacity-90'

const secondaryLinkClasses =
  'inline-flex h-11 items-center justify-center rounded-sm border border-primary bg-surface-white px-gutter-lg font-label text-label-lg text-on-surface transition-colors duration-state-change hover:bg-surface-container'

export function ProductUnavailableState() {
  return (
    <div className="mt-gutter-lg flex flex-col items-center justify-center gap-gutter-md border border-outline-variant bg-surface-white px-gutter-lg py-section text-center">
      <span className="inline-flex size-12 items-center justify-center rounded-full bg-soft-sage-tint text-soft-sage-deep">
        <Icon icon={PackageX} size="lg" />
      </span>

      <div className="flex flex-col gap-gutter-xs">
        <h1 className="font-headline text-headline-lg-mobile text-on-surface lg:text-headline-md">
          این محصول در دسترس نیست
        </h1>
        <p className="mx-auto max-w-prose font-body text-body-md text-on-surface-muted">
          اطلاعات این محصول هنوز در دسترس نیست یا محصول از کاتالوگ حذف شده است.
        </p>
      </div>

      <div className="flex flex-wrap items-center justify-center gap-gutter-sm">
        <Link to="/catalog" className={primaryLinkClasses}>
          بازگشت به کاتالوگ
        </Link>
        <Link to="/" className={secondaryLinkClasses}>
          صفحه اصلی
        </Link>
      </div>
    </div>
  )
}
