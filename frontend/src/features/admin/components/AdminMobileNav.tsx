
import { X } from 'lucide-react'
import { AdminSidebar } from './AdminSidebar'

type AdminMobileNavProps = {
  open: boolean
  onClose: () => void
}

export function AdminMobileNav({
  open,
  onClose,
}: AdminMobileNavProps) {
  if (!open) return null

  return (
    <div className="admin-mobile-overlay">
      <button
        type="button"
        className="admin-mobile-backdrop"
        onClick={onClose}
        aria-label="بستن منو"
      />

      <div
        className="admin-mobile-drawer"
        role="dialog"
        aria-modal="true"
        aria-label="منوی مدیریت"
      >
        <button
          type="button"
          className="admin-mobile-close"
          onClick={onClose}
          aria-label="بستن منو"
        >
          <X size={21} />
        </button>

        <AdminSidebar onNavigate={onClose} />
      </div>
    </div>
  )
}
