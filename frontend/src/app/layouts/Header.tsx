import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ArrowUpLeft, ChevronDown, Heart, Menu, Search, ShoppingBag, User } from 'lucide-react'
import { Link, useNavigate } from 'react-router'
import { useAuth } from '@/features/auth/useAuth'
import { useCartCount } from '@/features/cart/cart-count-context'
import { api } from '@/shared/lib/api'
import { cn } from '@/shared/lib/cn'
import { Icon } from '@/shared/ui/Icon'
import { MobileMenu } from './MobileMenu'
import { primaryNavigation } from './navigation'
import type { NavigationItem } from './navigation'

const iconLinkBase =
  'inline-flex size-11 shrink-0 items-center justify-center rounded-sm text-on-surface transition-colors duration-200 hover:bg-surface-container-low hover:text-dusty-pink-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary'

const desktopActionBase =
  'group inline-flex min-h-11 items-center justify-center gap-gutter-sm rounded-sm px-2 font-body text-body-sm text-on-surface transition-colors duration-200 hover:bg-surface-container-low hover:text-dusty-pink-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary'

export function Header() {
  const navigate = useNavigate()
  const [query, setQuery] = useState('')
  const [menuOpen, setMenuOpen] = useState(false)
  const [megaOpen, setMegaOpen] = useState(false)
  const [categoryNavigation, setCategoryNavigation] = useState<NavigationItem[]>([])
  const megaButtonRef = useRef<HTMLButtonElement>(null)
  const megaPanelRef = useRef<HTMLDivElement>(null)
  const { isAuthenticated, isLoading, status } = useAuth()
  const { itemCount } = useCartCount()
  const isAuthLoading = isLoading || status === 'loading'

  useEffect(() => {
    void api<Array<{ slug: string; name: string }>>('/catalog/categories/', { guest: false })
      .then((categories) =>
        setCategoryNavigation(
          categories.map((category) => ({
            label: category.name,
            to: `/catalog?group=${encodeURIComponent(category.slug)}`,
          })),
        ),
      )
      .catch(() => setCategoryNavigation([]))
  }, [])

  useEffect(() => {
    if (!megaOpen) return

    function closeOnEscape(event: KeyboardEvent) {
      if (event.key !== 'Escape') return
      setMegaOpen(false)
      megaButtonRef.current?.focus()
    }

    function closeOnOutside(event: MouseEvent) {
      const target = event.target as Node
      if (!megaButtonRef.current?.contains(target) && !megaPanelRef.current?.contains(target)) {
        setMegaOpen(false)
      }
    }

    document.addEventListener('keydown', closeOnEscape)
    document.addEventListener('mousedown', closeOnOutside)
    return () => {
      document.removeEventListener('keydown', closeOnEscape)
      document.removeEventListener('mousedown', closeOnOutside)
    }
  }, [megaOpen])

  function handleSearchSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const trimmedQuery = query.trim()
    navigate(trimmedQuery ? `/search?q=${encodeURIComponent(trimmedQuery)}` : '/search')
  }

  function closeNavigation() {
    setMegaOpen(false)
    setMenuOpen(false)
  }

  const accountHref = isAuthenticated ? '/account' : '/login'
  const accountLabel = isAuthenticated ? 'حساب کاربری' : 'ورود به حساب'

  return (
    <>
      <div className="border-b border-outline-variant/50 bg-warm-ivory px-page-margin-mobile py-1.5 text-on-surface lg:px-page-margin">
        <p className="mx-auto max-w-[92rem] text-center font-body text-[11px] leading-5 text-on-surface-muted">
          استایل تو، امضای تو
        </p>
      </div>

      <header
        onMouseLeave={() => setMegaOpen(false)}
        className="sticky top-0 z-40 border-b border-outline-variant/70 bg-surface-white/95 backdrop-blur-lg"
      >
        <div className="container-editorial hidden min-h-[76px] items-center justify-between gap-gutter-lg lg:flex">
          <Link
            to="/"
            aria-label="مدیسا، صفحه اصلی"
            onClick={closeNavigation}
            className="group flex shrink-0 items-center gap-gutter-md"
          >
            <span
              dir="ltr"
              className="font-brand text-[29px] uppercase leading-none tracking-[0.24em] text-on-surface transition-colors group-hover:text-dusty-pink-deep"
            >
              MEDISA
            </span>
            <span className="hidden border-s border-outline-variant ps-gutter-md xl:block">
              <span className="font-body text-body-sm text-on-surface-muted">مدیسا</span>
            </span>
          </Link>

          <form
            role="search"
            aria-label="جستجو در مدیسا"
            onSubmit={handleSearchSubmit}
            className="relative flex h-11 min-w-48 max-w-[26rem] flex-1 items-center rounded-full border border-outline-variant bg-surface-container-low transition-colors focus-within:border-on-surface"
          >
            <Icon icon={Search} size="sm" className="pointer-events-none absolute start-3.5 text-on-surface-muted" />
            <input
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="جستجو در محصولات"
              aria-label="جستجوی محصولات"
              className="h-full w-full rounded-full border-0 bg-transparent pe-4 ps-11 font-body text-body-sm text-on-surface outline-none placeholder:text-on-surface-muted focus:ring-0"
            />
          </form>

          <div className="flex shrink-0 items-center gap-1">
            {isAuthLoading ? (
              <span
                role="status"
                aria-label="در حال بررسی وضعیت حساب"
                aria-busy="true"
                className="inline-flex size-11 items-center justify-center text-on-surface-muted"
              >
                <Icon icon={User} size="md" />
              </span>
            ) : status === 'error' ? (
              <span aria-label="وضعیت حساب در دسترس نیست" className={desktopActionBase}>
                <Icon icon={User} size="md" />
                <span className="hidden xl:inline">حساب</span>
              </span>
            ) : (
              <Link to={accountHref} aria-label={accountLabel} className={desktopActionBase}>
                <Icon icon={User} size="md" />
                <span className="hidden xl:inline">حساب</span>
              </Link>
            )}
            <Link to="/wishlist" aria-label="علاقه‌مندی‌ها" className={desktopActionBase}>
              <Icon icon={Heart} size="md" />
              <span className="hidden xl:inline">علاقه‌مندی‌ها</span>
            </Link>
            <Link to="/cart" aria-label="سبد خرید" className={cn(desktopActionBase, 'relative')}>
              <Icon icon={ShoppingBag} size="md" />
              <span className="hidden xl:inline">سبد خرید</span>
              {itemCount > 0 ? (
                <span className="absolute -end-1 -top-1 inline-flex min-w-5 items-center justify-center rounded-full bg-dusty-pink px-1 font-label text-[10px] leading-5 text-on-dusty-pink">
                  {itemCount > 99 ? '۹۹+' : itemCount.toLocaleString('fa-IR')}
                </span>
              ) : null}
            </Link>
          </div>
        </div>

        <div className="hidden border-t border-outline-variant/50 lg:block">
          <nav aria-label="منوی اصلی" className="container-editorial flex h-11 items-center justify-center gap-gutter-xl">
            {primaryNavigation.map((item) => (
              <Link
                key={item.to}
                to={item.to}
                onClick={() => setMegaOpen(false)}
                className="inline-flex min-h-10 items-center whitespace-nowrap font-label text-label-md text-on-surface transition-colors hover:text-dusty-pink-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
              >
                {item.label}
              </Link>
            ))}
            <button
              ref={megaButtonRef}
              type="button"
              aria-expanded={megaOpen}
              aria-haspopup="true"
              aria-controls="medisa-category-navigation"
              onClick={() => setMegaOpen((current) => !current)}
              className={cn(
                'inline-flex min-h-10 items-center gap-gutter-xs whitespace-nowrap font-label text-label-md transition-colors hover:text-dusty-pink-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary',
                megaOpen ? 'text-dusty-pink-deep' : 'text-on-surface',
              )}
            >
              دسته‌بندی‌ها
              <ChevronDown aria-hidden="true" size={15} className={cn('transition-transform', megaOpen && 'rotate-180')} />
            </button>
            <Link
              to="/catalog"
              onClick={() => setMegaOpen(false)}
              className="inline-flex min-h-10 items-center whitespace-nowrap font-label text-label-md text-on-surface transition-colors hover:text-dusty-pink-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
            >
              همه محصولات
            </Link>
          </nav>
        </div>

        {megaOpen ? (
          <div
            id="medisa-category-navigation"
            ref={megaPanelRef}
            className="absolute inset-x-0 top-full hidden max-h-[min(70svh,34rem)] overflow-y-auto border-y border-outline-variant bg-surface-white shadow-floating lg:block"
          >
            <div className="container-editorial grid grid-cols-12 gap-gutter-xl py-gutter-lg">
              <div className="col-span-8">
                <div className="mb-gutter-md flex items-center justify-between border-b border-outline-variant pb-gutter-sm">
                  <h2 className="font-title text-title-md text-on-surface">دسته‌های موجود</h2>
                  <Link
                    to="/catalog"
                    onClick={() => setMegaOpen(false)}
                    className="font-label text-label-sm text-on-surface-muted underline decoration-outline-variant underline-offset-4 transition-colors hover:text-on-surface"
                  >
                    همه محصولات
                  </Link>
                </div>
                <nav aria-label="دسته‌های فروشگاه" className="grid grid-cols-2 gap-x-gutter-lg gap-y-gutter-xs xl:grid-cols-3">
                  {categoryNavigation.length > 0 ? (
                    categoryNavigation.map((item) => (
                      <Link
                        key={item.to}
                        to={item.to}
                        onClick={() => setMegaOpen(false)}
                        className="group flex min-h-11 items-center justify-between gap-gutter-sm border-b border-outline-variant/60 py-gutter-xs font-body text-body-sm text-on-surface transition-colors hover:text-dusty-pink-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
                      >
                        <span>{item.label}</span>
                        <ArrowUpLeft aria-hidden="true" size={14} className="shrink-0 text-on-surface-muted transition-transform group-hover:-translate-x-0.5 group-hover:-translate-y-0.5" />
                      </Link>
                    ))
                  ) : (
                    <p role="status" className="col-span-full py-gutter-sm font-body text-body-sm text-on-surface-muted">
                      دسته‌بندی‌ها در حال بارگذاری هستند.
                    </p>
                  )}
                </nav>
              </div>

              <div className="col-span-4 flex flex-col justify-between gap-gutter-lg border-s border-outline-variant ps-gutter-xl">
                <div className="flex flex-col gap-gutter-sm">
                  <span className="eyebrow">MEDISA</span>
                  <p className="max-w-xs font-headline text-headline-md leading-snug text-on-surface">
                    انتخابی برای استایل شخصی تو.
                  </p>
                </div>
                <Link to="/catalog?sort=newest" onClick={() => setMegaOpen(false)} className="link-editorial w-fit text-on-surface">
                  تازه‌های مدیسا
                  <ArrowUpLeft aria-hidden="true" size={14} />
                </Link>
              </div>
            </div>
          </div>
        ) : null}

        <div className="grid min-h-[68px] grid-cols-[1fr_auto_1fr] items-center gap-1 px-3 lg:hidden">
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={() => setMenuOpen(true)}
              aria-label="باز کردن منو"
              aria-haspopup="dialog"
              aria-expanded={menuOpen}
              className={iconLinkBase}
            >
              <Icon icon={Menu} size="md" />
            </button>
            <Link to="/search" aria-label="جستجو" className={iconLinkBase}>
              <Icon icon={Search} size="md" />
            </Link>
          </div>

          <Link to="/" aria-label="مدیسا، صفحه اصلی" onClick={closeNavigation} className="flex flex-col items-center justify-self-center">
            <span dir="ltr" className="font-brand text-[22px] uppercase leading-none tracking-[0.22em] text-on-surface">
              MEDISA
            </span>
            <span className="mt-1 font-body text-[10px] leading-4 text-on-surface-muted">مدیسا</span>
          </Link>

          <div className="flex items-center justify-self-end gap-0.5">
            {isAuthLoading ? (
              <span role="status" aria-label="در حال بررسی وضعیت حساب" aria-busy="true" className="inline-flex size-11 items-center justify-center text-on-surface-muted">
                <Icon icon={User} size="md" />
              </span>
            ) : status === 'error' ? (
              <span aria-label="وضعیت حساب در دسترس نیست" className={iconLinkBase}>
                <Icon icon={User} size="md" />
              </span>
            ) : (
              <Link to={accountHref} aria-label={accountLabel} className={iconLinkBase}>
                <Icon icon={User} size="md" />
              </Link>
            )}
            <Link to="/wishlist" aria-label="علاقه‌مندی‌ها" className={iconLinkBase}>
              <Icon icon={Heart} size="md" />
            </Link>
            <Link to="/cart" aria-label="سبد خرید" className={cn(iconLinkBase, 'relative')}>
              <Icon icon={ShoppingBag} size="md" />
              {itemCount > 0 ? (
                <span className="absolute -end-1 -top-1 inline-flex min-w-5 items-center justify-center rounded-full bg-dusty-pink px-1 font-label text-[10px] leading-5 text-on-dusty-pink">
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
