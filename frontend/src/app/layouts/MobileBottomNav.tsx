import {
  Home,
  LayoutGrid,
  Search,
  ShoppingBag,
  User,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { NavLink } from 'react-router'
import { cn } from '@/shared/lib/cn'
import { Icon } from '@/shared/ui/Icon'

interface BottomNavigationItem {
  to: string
  label: string
  icon: LucideIcon
  end?: boolean
}

const bottomNavigation: BottomNavigationItem[] = [
  { to: '/', label: 'خانه', icon: Home, end: true },
  { to: '/catalog', label: 'دسته‌بندی', icon: LayoutGrid },
  { to: '/search', label: 'جستجو', icon: Search },
  { to: '/cart', label: 'سبد خرید', icon: ShoppingBag },
  { to: '/account', label: 'پروفایل', icon: User },
]

export function MobileBottomNav() {
  return (
    <nav
      aria-label="ناوبری پایین"
      className="fixed inset-x-0 bottom-0 z-30 border-t border-outline-variant bg-surface-white pb-[env(safe-area-inset-bottom)] lg:hidden"
    >
      <div className="grid h-16 grid-cols-5 items-center px-gutter-sm">
        {bottomNavigation.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            className={({ isActive }) =>
              cn(
                'flex flex-col items-center justify-center gap-0.5 transition-colors duration-state-change',
                isActive
                  ? 'text-primary'
                  : 'text-on-surface-muted hover:text-on-surface',
              )
            }
          >
            {({ isActive }) => (
              <>
                <Icon
                  icon={item.icon}
                  size="md"
                  strokeWidth={isActive ? 2 : 1.5}
                />
                <span className="font-label text-label-sm">{item.label}</span>
              </>
            )}
          </NavLink>
        ))}
      </div>
    </nav>
  )
}
