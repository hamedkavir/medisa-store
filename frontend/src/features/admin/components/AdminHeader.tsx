
import { LogOut, Menu } from 'lucide-react'

type AdminHeaderProps = {
  userLabel: string
  onMenuClick: () => void
  onLogout: () => void
}

export function AdminHeader({
  userLabel,
  onMenuClick,
  onLogout,
}: AdminHeaderProps) {
  return (
    <header className="admin-header">
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          onClick={onMenuClick}
          className="admin-icon-button md:hidden"
          aria-label="باز کردن منو"
          aria-haspopup="dialog"
        >
          <Menu size={21} />
        </button>

        <div className="min-w-0">
          <p className="admin-header-eyebrow">MEDISA / MANAGEMENT</p>
          <p className="admin-header-title">مرکز عملیات</p>
        </div>
      </div>

      <div className="flex shrink-0 items-center gap-3">
        <div className="hidden text-left sm:block">
          <p className="admin-user-name">{userLabel}</p>
          <p className="admin-user-caption">حساب مدیریتی</p>
        </div>

        <button
          type="button"
          onClick={onLogout}
          className="admin-logout-button"
        >
          <LogOut size={17} />
          <span className="hidden sm:inline">خروج</span>
        </button>
      </div>
    </header>
  )
}
