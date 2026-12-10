import { Navigate, Outlet } from 'react-router'
import { useAuth } from '@/features/auth/useAuth'

export function AdminRoute() {
  const { user, status, isLoading, error, refreshUser } = useAuth()

  if (isLoading || status === 'loading') {
    return (
      <div
        dir="rtl"
        role="status"
        className="flex min-h-svh items-center justify-center font-body text-body-md text-on-surface-muted"
      >
        در حال بررسی دسترسی…
      </div>
    )
  }

  if (status === 'error') {
    return (
      <div
        dir="rtl"
        className="flex min-h-svh flex-col items-center justify-center gap-gutter-md p-gutter-lg text-center"
      >
        <h1 className="font-display text-title-lg text-on-surface">
          بررسی نشست ناموفق بود
        </h1>
        <p className="font-body text-body-md text-on-surface-muted">
          {error}
        </p>
        <button
          type="button"
          onClick={() => void refreshUser()}
          className="rounded-sm bg-primary px-gutter-lg py-gutter-sm font-label text-on-primary"
        >
          تلاش دوباره
        </button>
      </div>
    )
  }

  if (status !== 'authenticated' || !user?.is_staff) {
    return <Navigate to="/admin/login" replace />
  }

  return <Outlet />
}