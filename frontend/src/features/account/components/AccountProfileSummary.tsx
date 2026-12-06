import { LoaderCircle, LogOut, User } from 'lucide-react'
import { AuthBanner } from '@/features/auth/components/AuthBanner'
import { formatIranianMobile } from '@/features/auth/phone'
import type { AuthenticatedUser } from '@/features/auth/types'
import { Badge } from '@/shared/ui/Badge'
import { Icon } from '@/shared/ui/Icon'

export interface AccountProfileSummaryProps {
  user: AuthenticatedUser
  isLoggingOut: boolean
  logoutError?: string
  onLogout: () => void
}

export function AccountProfileSummary({
  user,
  isLoggingOut,
  logoutError,
  onLogout,
}: AccountProfileSummaryProps) {
  const displayName = [user.first_name, user.last_name]
    .filter(Boolean)
    .join(' ')
    .trim()

  return (
    <section className="flex flex-col gap-gutter-md rounded-sm border border-outline-variant bg-surface-white p-gutter-lg lg:p-gutter-xl">
      <h2 className="font-title text-title-lg text-on-surface">
        اطلاعات حساب
      </h2>

      <div className="flex flex-col gap-gutter-md sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-gutter-md">
          <span className="inline-flex size-14 shrink-0 items-center justify-center rounded-full bg-surface-container text-on-surface">
            <Icon icon={User} size="lg" />
          </span>

          <div className="flex min-w-0 flex-col gap-gutter-xs">
            <span className="break-words font-headline text-headline-md text-on-surface">
              {displayName || 'نام ثبت نشده است'}
            </span>
            <span
              dir="ltr"
              className="font-body text-body-sm text-on-surface-muted tabular-nums"
            >
              {formatIranianMobile(user.phone_number)}
            </span>
          </div>
        </div>

        <Badge variant={user.phone_verified ? 'sage' : 'neutral'}>
          {user.phone_verified ? 'شماره تأییدشده' : 'شماره تأییدنشده'}
        </Badge>
      </div>

      <div className="flex flex-col gap-gutter-sm border-t border-outline-variant pt-gutter-md sm:flex-row sm:items-center sm:justify-between">
        <p className="font-body text-body-sm text-on-surface-muted">
          این اطلاعات از سرویس حساب مدیسا خوانده شده است.
        </p>

        <button
          type="button"
          onClick={onLogout}
          disabled={isLoggingOut}
          aria-busy={isLoggingOut || undefined}
          className="inline-flex h-11 items-center justify-center gap-gutter-sm rounded-sm border border-outline-variant bg-surface-white px-gutter-lg font-label text-label-lg text-error transition-colors duration-state-change hover:bg-error-container disabled:cursor-not-allowed disabled:opacity-50"
        >
          {isLoggingOut ? (
            <LoaderCircle aria-hidden="true" className="size-4 animate-spin" />
          ) : (
            <Icon icon={LogOut} size="sm" />
          )}
          خروج از حساب
        </button>
      </div>

      {logoutError ? <AuthBanner tone="error">{logoutError}</AuthBanner> : null}
    </section>
  )
}
