import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { AuthApiError } from '@/features/auth/auth-service'
import { AuthBanner } from '@/features/auth/components/AuthBanner'
import { useAuth } from '@/features/auth/useAuth'
import { useToast } from '@/shared/ui/Toast'
import { AccountErrorState } from './components/AccountErrorState'
import { AccountNavigation } from './components/AccountNavigation'
import { AccountProfileSummary } from './components/AccountProfileSummary'
import { AccountSkeleton } from './components/AccountSkeleton'
import { AccountUnauthenticatedState } from './components/AccountUnauthenticatedState'

export function AccountPage() {
  const [isLoggingOut, setIsLoggingOut] = useState(false)
  const [logoutError, setLogoutError] = useState<string>()
  const {
    user,
    status,
    isLoading,
    error,
    refreshUser,
    logout,
    clearAuthentication,
  } = useAuth()
  const { notify } = useToast()
  const navigate = useNavigate()

  const isAuthLoading = isLoading || status === 'loading'

  function handleRetry() {
    setLogoutError(undefined)
    void refreshUser()
  }

  async function handleLogout() {
    setLogoutError(undefined)
    setIsLoggingOut(true)

    try {
      await logout()
    } catch (logoutFailure) {
      if (
        logoutFailure instanceof AuthApiError &&
        logoutFailure.status === 403
      ) {
        clearAuthentication()
        setIsLoggingOut(false)
        notify({
          tone: 'info',
          title: 'نشست منقضی شده',
          message: 'نشست شما منقضی شده بود. لطفاً دوباره وارد شوید.',
        })
        navigate('/login', { replace: true })
        return
      }

      setIsLoggingOut(false)
      setLogoutError('خروج از حساب انجام نشد. لطفاً دوباره تلاش کنید.')
      return
    }

    setIsLoggingOut(false)
    notify({
      tone: 'success',
      title: 'خروج انجام شد',
      message: 'با موفقیت از حساب کاربری خارج شدید.',
    })
    navigate('/login', { replace: true })
  }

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
        <span className="text-on-surface">حساب کاربری</span>
      </nav>

      <header className="mt-gutter-md flex flex-col gap-gutter-sm">
        <h1 className="font-display text-display-lg-mobile text-on-surface text-balance lg:text-display-lg">
          حساب کاربری
        </h1>
        <p className="max-w-prose font-body text-body-lg text-on-surface-muted text-pretty">
          مدیریت اطلاعات حساب، علاقه‌مندی‌ها و بخش‌های حساب کاربری مدیسا.
        </p>
      </header>

      {isAuthLoading && !user ? <AccountSkeleton /> : null}

      {!isAuthLoading && !user && status === 'unauthenticated' ? (
        <AccountUnauthenticatedState />
      ) : null}

      {!isAuthLoading && !user && status === 'error' ? (
        <AccountErrorState onRetry={handleRetry} />
      ) : null}

      {user ? (
        <div className="mt-gutter-lg flex flex-col gap-gutter-lg">
          {error ? <AuthBanner tone="error">{error}</AuthBanner> : null}

          <AccountProfileSummary
            user={user}
            isLoggingOut={isLoggingOut}
            logoutError={logoutError}
            onLogout={handleLogout}
          />

          <AccountNavigation />

          <p className="rounded-sm border border-outline-variant bg-surface-container p-gutter-md font-body text-body-sm text-on-surface-muted">
            ورود شما با کد یک‌بارمصرف و نشست امن مدیسا محافظت می‌شود. برای
            خروج از حساب، از دکمه خروج در کارت اطلاعات حساب استفاده کنید.
          </p>
        </div>
      ) : null}
    </section>
  )
}
