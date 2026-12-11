
import { useState } from 'react'
import { Outlet, useNavigate } from 'react-router'
import { useAuth } from '@/features/auth/useAuth'
import { AdminHeader } from './components/AdminHeader'
import { AdminMobileNav } from './components/AdminMobileNav'
import { AdminSidebar } from './components/AdminSidebar'

export function AdminLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [logoutError, setLogoutError] = useState<string>()
  const [mobileNavOpen, setMobileNavOpen] = useState(false)

  async function handleLogout() {
    setLogoutError(undefined)

    try {
      await logout()
      navigate('/admin/login', { replace: true })
    } catch {
      setLogoutError('خروج انجام نشد. لطفاً دوباره تلاش کنید.')
    }
  }

  const userLabel = user?.first_name || user?.phone_number || 'مدیر'

  return (
    <div dir="rtl" className="admin-shell font-body">
      <AdminHeader
        userLabel={userLabel}
        onMenuClick={() => setMobileNavOpen(true)}
        onLogout={() => void handleLogout()}
      />

      <div className="admin-workspace">
        <div className="hidden md:block">
          <AdminSidebar />
        </div>

        <main className="admin-main">
          <div className="admin-main-inner">
            {logoutError ? (
              <p
                role="alert"
                className="mb-5 border border-error/30 bg-error-container px-4 py-3 text-body-sm text-on-error-container"
              >
                {logoutError}
              </p>
            ) : null}

            <Outlet />
          </div>
        </main>
      </div>

      <AdminMobileNav
        open={mobileNavOpen}
        onClose={() => setMobileNavOpen(false)}
      />
    </div>
  )
}
