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
      className="fixed inset-x-0 bottom-0 z-30 border-t border-outline-variant/70 bg-surface-white/95 pb-[env(safe-area-inset-bottom)] shadow-soft backdrop-blur-lg lg:hidden"
    >
      <div className="grid h-16 grid-cols-5 items-stretch px-gutter-xs">
        {bottomNavigation.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            className={({ isActive }) =>
              cn(
                'relative flex min-w-0 flex-col items-center justify-center gap-0.5 rounded-sm transition-colors duration-200 focus-visible:z-10 focus-visible:outline-2 focus-visible:outline-offset-[-3px] focus-visible:outline-primary',
                isActive
                  ? 'text-dusty-pink-deep'
                  : 'text-on-surface-muted hover:text-on-surface',
              )
            }
          >
            {({ isActive }) => (
              <>
                <Icon icon={item.icon} size="md" strokeWidth={isActive ? 2 : 1.4} />
                <span className="max-w-full truncate font-label text-[11px] leading-4">{item.label}</span>
                {isActive ? <span className="absolute -top-0.5 h-px w-5 bg-dusty-pink-deep" /> : null}
              </>
            )}
          </NavLink>
        ))}
      </div>
    </nav>
  )
}
