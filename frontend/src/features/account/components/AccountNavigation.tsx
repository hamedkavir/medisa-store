import { ArrowLeft, Heart, MapPin, Package, User } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { Link } from 'react-router'
import { cn } from '@/shared/lib/cn'
import { Badge } from '@/shared/ui/Badge'
import { Icon } from '@/shared/ui/Icon'

interface AccountNavigationItem {
  title: string
  description: string
  icon: LucideIcon
  to?: string
  current?: boolean
}

const navigationItems: AccountNavigationItem[] = [
  {
    title: 'پروفایل',
    description: 'اطلاعات حساب و شماره موبایل',
    icon: User,
    to: '/account',
    current: true,
  },
  {
    title: 'آدرس‌ها',
    description: 'افزودن، ویرایش و انتخاب نشانی پیش‌فرض',
    icon: MapPin,
    to: '/account/addresses',
  },
  {
    title: 'سفارش‌ها',
    description: 'تاریخچه، وضعیت و پیگیری پرداخت سفارش‌ها',
    icon: Package,
    to: '/account/orders',
  },
  {
    title: 'علاقه‌مندی‌ها',
    description: 'مشاهده محصولات ذخیره‌شده',
    icon: Heart,
    to: '/wishlist',
  },
]

export function AccountNavigation() {
  return (
    <nav aria-label="بخش‌های حساب کاربری">
      <ul className="grid gap-gutter-md sm:grid-cols-2">
        {navigationItems.map((item) => {
          const cardContent = (
            <>
              <div className="flex items-center justify-between gap-gutter-sm">
                <span className="inline-flex size-10 items-center justify-center rounded-full bg-surface-container text-on-surface">
                  <Icon icon={item.icon} size="md" />
                </span>

                {item.to ? (
                  item.current ? (
                    <Badge variant="sage">فعال</Badge>
                  ) : (
                    <Icon
                      icon={ArrowLeft}
                      size="sm"
                      className="text-on-surface-muted transition-transform duration-state-change group-hover:-translate-x-0.5"
                    />
                  )
                ) : (
                  <Badge variant="outline">به‌زودی</Badge>
                )}
              </div>

              <span className="flex flex-col gap-gutter-xs">
                <span className="font-title text-title-md text-on-surface">
                  {item.title}
                </span>
                <span className="font-body text-body-sm text-on-surface-muted">
                  {item.description}
                </span>
              </span>
            </>
          )

          return (
            <li key={item.title} className="h-full">
              {item.to ? (
                <Link
                  to={item.to}
                  aria-current={item.current ? 'page' : undefined}
                  className={cn(
                    'group flex h-full flex-col gap-gutter-md rounded-sm border p-gutter-lg transition-colors duration-state-change',
                    item.current
                      ? 'border-primary bg-surface-container'
                      : 'border-outline-variant bg-surface-white hover:border-primary',
                  )}
                >
                  {cardContent}
                </Link>
              ) : (
                <div
                  aria-disabled="true"
                  className="flex h-full flex-col gap-gutter-md rounded-sm border border-outline-variant bg-surface-white p-gutter-lg opacity-70"
                >
                  {cardContent}
                </div>
              )}
            </li>
          )
        })}
      </ul>
    </nav>
  )
}
