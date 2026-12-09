import { ArrowUpLeft, ChevronDown, Heart, LoaderCircle, Search, ShoppingBag, User } from 'lucide-react'
import { Link } from 'react-router'
import { useAuth } from '@/features/auth/useAuth'
import { Icon } from '@/shared/ui/Icon'
import { Modal } from '@/shared/ui/Modal'
import { accountNavigation, primaryNavigation } from './navigation'
import type { NavigationItem } from './navigation'

export interface MobileMenuProps {
  open: boolean
  onClose: () => void
  categories: NavigationItem[]
}

export function MobileMenu({ open, onClose, categories }: MobileMenuProps) {
  const { isAuthenticated, isLoading, status } = useAuth()
  const isAuthLoading = isLoading || status === 'loading'

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="مدیسا"
      description="استایل تو، امضای تو"
      size="sm"
      variant="drawer"
    >
      <nav aria-label="منوی موبایل" className="flex flex-col gap-gutter-lg">
        <div className="grid grid-cols-2 gap-gutter-sm">
          <Link to="/search" onClick={onClose} className="flex min-h-14 items-center gap-gutter-sm rounded-sm border border-outline-variant/70 bg-surface-container-low px-gutter-sm font-label text-label-md transition-colors hover:border-outline hover:bg-surface-container focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary">
            <Icon icon={Search} size="md" />
            <span>جستجو</span>
          </Link>
          <Link to="/cart" onClick={onClose} className="flex min-h-14 items-center gap-gutter-sm rounded-sm border border-outline-variant/70 bg-surface-container-low px-gutter-sm font-label text-label-md transition-colors hover:border-outline hover:bg-surface-container focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary">
            <Icon icon={ShoppingBag} size="md" />
            <span>سبد خرید</span>
          </Link>
          <Link to="/wishlist" onClick={onClose} className="flex min-h-14 items-center gap-gutter-sm rounded-sm border border-outline-variant/70 bg-surface-container-low px-gutter-sm font-label text-label-md transition-colors hover:border-outline hover:bg-surface-container focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary">
            <Icon icon={Heart} size="md" />
            <span>علاقه‌مندی‌ها</span>
          </Link>
          <Link to={isAuthenticated ? '/account' : '/login'} onClick={onClose} className="flex min-h-14 items-center gap-gutter-sm rounded-sm border border-outline-variant/70 bg-surface-container-low px-gutter-sm font-label text-label-md transition-colors hover:border-outline hover:bg-surface-container focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary">
            {isAuthLoading ? <LoaderCircle aria-hidden="true" className="size-5 animate-spin" /> : <Icon icon={User} size="md" />}
            <span>{isAuthenticated ? 'حساب من' : 'ورود'}</span>
          </Link>
        </div>

        <div className="flex flex-col">
          <span className="eyebrow mb-gutter-sm">فروشگاه</span>
          {primaryNavigation.map((item) => (
            <Link
              key={item.to}
              to={item.to}
              onClick={onClose}
              className="group flex min-h-12 items-center justify-between border-b border-outline-variant/70 py-gutter-sm font-title text-title-md text-on-surface transition-colors hover:text-dusty-pink-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
            >
              <span>{item.label}</span>
              <ArrowUpLeft size={15} className="text-on-surface-muted transition-transform group-hover:-translate-x-0.5 group-hover:-translate-y-0.5" />
            </Link>
          ))}
        </div>

        <details className="group border-b border-outline-variant pb-gutter-sm">
          <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between py-gutter-sm font-title text-title-md text-on-surface focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary [&::-webkit-details-marker]:hidden">
            دسته‌بندی‌ها
            <ChevronDown size={16} className="text-on-surface-muted transition-transform group-open:rotate-180" />
          </summary>
          <div className="grid grid-cols-2 gap-x-gutter-md">
            {categories.length > 0 ? (
              categories.map((item, index) => (
                <Link
                  key={item.to}
                  to={item.to}
                  onClick={onClose}
                  className="flex min-h-11 items-center gap-gutter-sm border-b border-outline-variant/50 py-gutter-xs font-body text-body-sm text-on-surface-muted transition-colors hover:text-on-surface focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
                >
                  <span className="font-brand text-[11px] text-outline">{String(index + 1).padStart(2, '0')}</span>
                  <span>{item.label}</span>
                </Link>
              ))
            ) : (
              <p className="col-span-2 py-gutter-sm font-body text-body-sm text-on-surface-muted">دسته‌بندی‌ها در حال بارگذاری هستند.</p>
            )}
          </div>
        </details>

        <div className="flex flex-col">
          <span className="eyebrow mb-gutter-sm">حساب کاربری</span>
          {isAuthLoading && !isAuthenticated ? (
            <div className="flex items-center justify-between border-b border-outline-variant py-gutter-sm font-label text-label-lg text-on-surface-muted">
              <span>در حال بررسی وضعیت حساب…</span>
              <LoaderCircle aria-hidden="true" className="size-4 animate-spin" />
            </div>
          ) : null}
          {!isAuthLoading && !isAuthenticated && status === 'error' ? (
            <div className="border-b border-outline-variant py-gutter-sm font-body text-body-sm text-on-surface-muted">
              وضعیت حساب در دسترس نیست. برای تلاش دوباره به صفحه حساب کاربری بروید.
            </div>
          ) : null}
          {accountNavigation.map((item) => {
            if (item.to === '/account' && !isAuthenticated) return null
            if (item.to === '/login' && (isAuthenticated || isAuthLoading || status === 'error')) return null
            return (
              <Link
                key={item.to}
                to={item.to}
                onClick={onClose}
                className="group flex min-h-12 items-center justify-between border-b border-outline-variant/70 py-gutter-sm font-label text-label-lg text-on-surface transition-colors hover:text-dusty-pink-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary last:border-b-0"
              >
                <span>{item.label}</span>
                <ArrowUpLeft size={15} className="text-on-surface-muted transition-transform group-hover:-translate-x-0.5 group-hover:-translate-y-0.5" />
              </Link>
            )
          })}
        </div>

        <div className="mt-auto border-t border-outline-variant pt-gutter-md">
          <span dir="ltr" className="editorial-serif text-[20px] tracking-[0.28em] text-on-surface">
            MEDISA
          </span>
          <p className="mt-gutter-xs font-body text-body-sm text-on-surface-muted">
            انتخاب‌های ساده و ماندگار برای استایل روزمره و مناسبتی.
          </p>
        </div>
      </nav>
    </Modal>
  )
}
