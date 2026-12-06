import { useEffect, useRef } from 'react'
import { CheckCircle2 } from 'lucide-react'
import { Link } from 'react-router'
import { Icon } from '@/shared/ui/Icon'
import { formatIranianMobile } from '../phone'
import type { AuthenticatedUser } from '../types'

export interface LoginSuccessProps {
  user: AuthenticatedUser
}

const primaryLinkClasses =
  'inline-flex h-11 items-center justify-center rounded-sm bg-primary px-gutter-xl font-label text-label-lg text-on-primary transition-colors duration-state-change hover:opacity-90'

const secondaryLinkClasses =
  'inline-flex h-11 items-center justify-center rounded-sm border border-primary bg-surface-white px-gutter-lg font-label text-label-lg text-on-surface transition-colors duration-state-change hover:bg-surface-container'

export function LoginSuccess({ user }: LoginSuccessProps) {
  const headingRef = useRef<HTMLHeadingElement>(null)

  useEffect(() => {
    headingRef.current?.focus()
  }, [])

  return (
    <div className="flex flex-col items-center gap-gutter-md text-center">
      <span className="inline-flex size-12 items-center justify-center rounded-full bg-soft-sage-tint text-soft-sage-deep">
        <Icon icon={CheckCircle2} size="lg" />
      </span>

      <div className="flex flex-col gap-gutter-xs">
        <h1
          ref={headingRef}
          tabIndex={-1}
          className="font-headline text-headline-md text-on-surface focus:outline-none"
        >
          ورود موفق
        </h1>
        <p className="font-body text-body-sm text-on-surface-muted">
          با موفقیت وارد حساب کاربری مدیسا شدید. اگر قبلاً حساب نداشتید، حساب
          شما به‌صورت خودکار ایجاد شد.
        </p>
      </div>

      <div className="w-full rounded-sm border border-outline-variant bg-surface-container px-gutter-md py-gutter-sm text-start">
        <p className="font-body text-body-sm text-on-surface-muted">
          شماره موبایل:{' '}
          <span className="font-label text-label-md text-on-surface tabular-nums">
            {formatIranianMobile(user.phone_number)}
          </span>
        </p>
      </div>

      <div className="flex w-full flex-col gap-gutter-xs">
        <Link to="/" className={primaryLinkClasses}>
          بازگشت به فروشگاه
        </Link>
        <Link to="/account" className={secondaryLinkClasses}>
          مشاهده حساب کاربری
        </Link>
      </div>
    </div>
  )
}
