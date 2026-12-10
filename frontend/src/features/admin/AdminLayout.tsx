import { useState } from 'react'
import { Link, Outlet, useNavigate } from 'react-router'
import { useAuth } from '@/features/auth/useAuth'

export function AdminLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [logoutError, setLogoutError] = useState<string>()

  async function handleLogout() {
    setLogoutError(undefined)

    try {
      await logout()
      navigate('/admin/login', { replace: true })
    } catch {
      setLogoutError('خروج انجام نشد. لطفاً دوباره تلاش کنید.')
    }
  }

  return (
    <div
      dir="rtl"
      className="flex min-h-svh flex-col bg-surface font-body text-on-surface"
    >
      <header className="border-b border-outline-variant bg-surface-white">
        <div className="mx-auto flex w-full max-w-7xl items-center justify-between gap-gutter-md px-page-margin-mobile py-gutter-md lg:px-page-margin">
          <Link to="/admin" className="flex flex-col">
            <span
              dir="ltr"
              className="editorial-serif text-xl tracking-[0.18em]"
            >
              MEDISA
            </span>
            <span className="mt-1 text-body-xs text-on-surface-muted">
              پنل مدیریت
            </span>
          </Link>

          <div className="flex items-center gap-gutter-md">
            <span className="hidden text-body-sm text-on-surface-muted sm:inline">
              {user?.first_name || user?.phone_number}
            </span>

            <button
              type="button"
              onClick={() => void handleLogout()}
              className="rounded-sm border border-outline-variant px-gutter-md py-gutter-sm text-label-sm hover:bg-surface-container"
            >
              خروج
            </button>
          </div>
        </div>
      </header>

      {logoutError ? (
        <p role="alert" className="px-gutter-md pt-gutter-sm text-center text-body-sm text-error">
          {logoutError}
        </p>
      ) : null}

      <div className="mx-auto flex w-full max-w-7xl flex-1">
        <aside className="hidden w-60 shrink-0 border-l border-outline-variant bg-surface-white p-gutter-md md:block">
          <nav aria-label="ناوبری مدیریت" className="flex flex-col gap-gutter-xs">
            <Link
              to="/admin"
              className="rounded-sm px-gutter-md py-gutter-sm text-body-sm hover:bg-surface-container"
            >
              داشبورد
            </Link>
          </nav>
        </aside>

        <main className="min-w-0 flex-1 p-gutter-md sm:p-section">
          <Outlet />
        </main>
      </div>
    </div>
  )
}