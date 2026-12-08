import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Heart, Menu, Search, ShoppingBag, User } from 'lucide-react'
import { Link, useNavigate } from 'react-router'
import { useAuth } from '@/features/auth/useAuth'
import { useCartCount } from '@/features/cart/cart-count-context'
import { cn } from '@/shared/lib/cn'
import { Icon } from '@/shared/ui/Icon'
import { MobileMenu } from './MobileMenu'
import { primaryNavigation } from './navigation'
import { api } from '@/shared/lib/api'
import type { NavigationItem } from './navigation'

const iconLinkBase =
  'inline-flex items-center justify-center rounded-full text-on-surface transition-colors duration-state-change hover:bg-surface-container focus-visible:bg-surface-container'

export function Header() {
  const navigate = useNavigate()
  const [query, setQuery] = useState('')
  const [menuOpen, setMenuOpen] = useState(false)
  const [categoryNavigation, setCategoryNavigation] = useState<NavigationItem[]>([])
  const { isAuthenticated, isLoading, status } = useAuth()
  const { itemCount } = useCartCount()
  const isAuthLoading = isLoading || status === 'loading'
  useEffect(() => { void api<Array<{ slug: string; name: string }>>('/catalog/categories/', { guest: false }).then((categories) => setCategoryNavigation(categories.map((category) => ({ label: category.name, to: `/catalog?group=${encodeURIComponent(category.slug)}` })))).catch(() => setCategoryNavigation([])) }, [])
  const navigationItems = [...primaryNavigation, ...categoryNavigation]

  function handleSearchSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const trimmedQuery = query.trim()
    navigate(
      trimmedQuery
        ? `/search?q=${encodeURIComponent(trimmedQuery)}`
        : '/search',
    )
  }

  return (
    <>
      <div className="bg-primary px-page-margin-mobile py-gutter-xs text-center text-on-primary lg:px-page-margin">
        <p className="font-label text-label-sm lg:text-label-md">
          ارسال رایگان به سراسر ایران برای سفارش‌های بالای ۲,۰۰۰,۰۰۰ تومان
        </p>
      </div>

      <header className="sticky top-0 z-30 border-b border-outline-variant bg-surface-white">
        <div className="mx-auto hidden h-20 max-w-7xl items-center justify-between gap-gutter-lg px-page-margin lg:flex">
          <Link
            to="/"
            aria-label="مدیسا، صفحه اصلی"
            className="flex shrink-0 items-center gap-gutter-sm"
          >
            <span
              dir="ltr"
              className="font-brand text-brand-wordmark uppercase tracking-widest text-on-surface"
            >
              MEDISA
            </span>
            <span className="border-r border-outline-variant pr-gutter-sm font-label text-label-md text-on-surface-muted">
              مدیسا
            </span>
          </Link>

          <nav
            aria-label="منوی اصلی"
            className="no-scrollbar flex min-w-0 flex-1 items-center gap-gutter-md overflow-x-auto"
          >
            {navigationItems.map((item) => (
              <Link
                key={item.to}
                to={item.to}
                className={cn(
                  'shrink-0 whitespace-nowrap font-label text-label-md text-on-surface transition-colors duration-state-change hover:text-dusty-pink-deep xl:text-label-lg',
                  item.secondary && 'hidden xl:inline-flex',
                )}
              >
                {item.label}
              </Link>
            ))}
          </nav>

          <div className="flex shrink-0 items-center gap-gutter-md">
            <form
              role="search"
              aria-label="جستجو در مدیسا"
              onSubmit={handleSearchSubmit}
              className="relative flex w-48 items-center xl:w-56"
            >
              <Icon
                icon={Search}
                size="sm"
                className="pointer-events-none absolute start-gutter-sm text-on-surface-muted"
              />
              <input
                type="search"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="جستجوی پوشاک، مانتو، اکسسوری…"
                aria-label="جستجوی محصولات"
                className="h-9 w-full rounded-sm border border-outline-variant bg-surface-container pe-gutter-sm ps-9 font-body text-body-sm text-on-surface transition-colors duration-state-change placeholder:text-outline focus:border-primary focus:outline-none focus-visible:ring-1 focus-visible:ring-primary"
              />
            </form>

            {isAuthenticated ? (
              <Link
                to="/account"
                aria-label="حساب کاربری"
                className={cn(iconLinkBase, 'size-10')}
              >
                <Icon icon={User} size="md" />
              </Link>
            ) : isAuthLoading ? (
              <span
                role="status"
                aria-label="در حال بررسی وضعیت حساب"
                aria-busy="true"
                className="inline-flex size-10 items-center justify-center rounded-full text-on-surface-muted"
              >
                <Icon icon={User} size="md" />
              </span>
            ) : status === 'error' ? (
              <span
                aria-label="وضعیت حساب در دسترس نیست"
                className="inline-flex size-10 items-center justify-center rounded-full text-on-surface-muted"
              >
                <Icon icon={User} size="md" />
              </span>
            ) : (
              <Link
                to="/login"
                aria-label="ورود به حساب"
                className={cn(iconLinkBase, 'size-10')}
              >
                <Icon icon={User} size="md" />
              </Link>
            )}
            <Link
              to="/wishlist"
              aria-label="علاقه‌مندی‌ها"
              className={cn(iconLinkBase, 'size-10')}
            >
              <Icon icon={Heart} size="md" />
            </Link>
            <Link
              to="/cart"
              aria-label="سبد خرید"
              className={cn(iconLinkBase, 'relative size-10')}
            >
              <Icon icon={ShoppingBag} size="md" />
              {itemCount > 0 ? (
                <span className="absolute -end-1 -top-1 inline-flex min-w-5 items-center justify-center rounded-full bg-primary px-1 text-[10px] font-label leading-5 text-on-primary">
                  {itemCount > 99 ? '۹۹+' : itemCount.toLocaleString('fa-IR')}
                </span>
              ) : null}
            </Link>
          </div>
        </div>

        <div className="grid h-14 grid-cols-[auto_1fr_auto] items-center gap-gutter-sm px-page-margin-mobile lg:hidden">
          <div className="flex items-center gap-gutter-xs">
            <button
              type="button"
              onClick={() => setMenuOpen(true)}
              aria-label="باز کردن منو"
              aria-haspopup="dialog"
              aria-expanded={menuOpen}
              className={cn(iconLinkBase, 'size-9')}
            >
              <Icon icon={Menu} size="md" />
            </button>
            <Link
              to="/search"
              aria-label="جستجو"
              className={cn(iconLinkBase, 'size-9')}
            >
              <Icon icon={Search} size="md" />
            </Link>
          </div>

          <Link
            to="/"
            aria-label="مدیسا، صفحه اصلی"
            className="justify-self-center"
          >
            <span
              dir="ltr"
              className="font-brand text-brand-wordmark-mobile uppercase tracking-widest text-on-surface"
            >
              MEDISA
            </span>
          </Link>

          <div className="flex items-center gap-gutter-xs">
            <Link
              to="/wishlist"
              aria-label="علاقه‌مندی‌ها"
              className={cn(iconLinkBase, 'size-9')}
            >
              <Icon icon={Heart} size="md" />
            </Link>
            <Link
              to="/cart"
              aria-label="سبد خرید"
              className={cn(iconLinkBase, 'relative size-9')}
            >
              <Icon icon={ShoppingBag} size="md" />
              {itemCount > 0 ? (
                <span className="absolute -end-1 -top-1 inline-flex min-w-5 items-center justify-center rounded-full bg-primary px-1 text-[10px] font-label leading-5 text-on-primary">
                  {itemCount > 99 ? '۹۹+' : itemCount.toLocaleString('fa-IR')}
                </span>
              ) : null}
            </Link>
          </div>
        </div>
      </header>

      <MobileMenu open={menuOpen} onClose={() => setMenuOpen(false)} categories={categoryNavigation} />
    </>
  )
}
