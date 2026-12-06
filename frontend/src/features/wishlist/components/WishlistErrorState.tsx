import { AlertCircle } from 'lucide-react'
import { Link } from 'react-router'
import { Button } from '@/shared/ui/Button'
import { Icon } from '@/shared/ui/Icon'

export interface WishlistErrorStateProps {
  onRetry?: () => void
}

const secondaryLinkClasses =
  'inline-flex h-11 items-center justify-center rounded-sm border border-primary bg-surface-white px-gutter-lg font-label text-label-lg text-on-surface transition-colors duration-state-change hover:bg-surface-container'

export function WishlistErrorState({ onRetry }: WishlistErrorStateProps) {
  return (
    <div
      role="alert"
      className="mt-gutter-lg flex flex-col items-center justify-center gap-gutter-md border border-outline-variant bg-surface-white px-gutter-lg py-section text-center"
    >
      <span className="inline-flex size-12 items-center justify-center rounded-full bg-dusty-pink-tint text-dusty-pink-deep">
        <Icon icon={AlertCircle} size="lg" />
      </span>

      <div className="flex flex-col gap-gutter-xs">
        <h2 className="font-headline text-headline-md text-on-surface">
          خطا در دریافت علاقه‌مندی‌ها
        </h2>
        <p className="mx-auto max-w-prose font-body text-body-md text-on-surface-muted">
          فهرست علاقه‌مندی‌ها دریافت نشد. لطفاً دوباره تلاش کنید.
        </p>
      </div>

      <div className="flex flex-wrap items-center justify-center gap-gutter-sm">
        <Button onClick={onRetry ?? (() => window.location.reload())}>
          تلاش دوباره
        </Button>
        <Link to="/catalog" className={secondaryLinkClasses}>
          بازگشت به کاتالوگ
        </Link>
      </div>
    </div>
  )
}
