
import type { LucideIcon } from 'lucide-react'
import { NavLink } from 'react-router'

type AdminNavItemProps = {
  to: string
  label: string
  icon: LucideIcon
  end?: boolean
  onNavigate?: () => void
}

export function AdminNavItem({
  to,
  label,
  icon: Icon,
  end = false,
  onNavigate,
}: AdminNavItemProps) {
  return (
    <NavLink
      to={to}
      end={end}
      onClick={onNavigate}
      className={({ isActive }) =>
        `admin-nav-item ${isActive ? 'admin-nav-item-active' : ''}`
      }
    >
      <Icon size={18} strokeWidth={1.8} />
      <span>{label}</span>
    </NavLink>
  )
}
