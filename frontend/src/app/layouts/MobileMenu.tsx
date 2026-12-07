import { ArrowLeft, LoaderCircle } from 'lucide-react'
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
      title="منو"
      description="دسترسی سریع به بخش‌های مدیسا"
      size="sm"
    >
      <nav aria-label="منوی موبایل" className="flex flex-col">
        <div className="flex flex-col">
          {[...primaryNavigation, ...categories].map((item) => (
            <Link
              key={item.to}
              to={item.to}
              onClick={onClose}
              className="flex items-center justify-between border-b border-outline-variant py-gutter-sm font-label text-label-lg text-on-surface transition-colors duration-state-change last:border-b-0 hover:text-dusty-pink-deep"
            >
              <span>{item.label}</span>
              <Icon
                icon={ArrowLeft}
                size="sm"
                className="text-on-surface-muted"
              />
            </Link>
          ))}
        </div>

        <div className="my-gutter-md border-t border-outline-variant" />

        <div className="flex flex-col">
          {isAuthLoading && !isAuthenticated ? (
            <div
              role="status"
              aria-live="polite"
              className="flex items-center justify-between border-b border-outline-variant py-gutter-sm font-label text-label-lg text-on-surface-muted"
            >
              <span>در حال بررسی وضعیت حساب…</span>
              <LoaderCircle
                aria-hidden="true"
                className="size-4 animate-spin"
              />
            </div>
          ) : null}

          {!isAuthLoading && !isAuthenticated && status === 'error' ? (
            <div className="border-b border-outline-variant py-gutter-sm font-body text-body-sm text-on-surface-muted">
              وضعیت حساب در دسترس نیست. برای تلاش دوباره به صفحه حساب کاربری
              بروید.
            </div>
          ) : null}

          {accountNavigation.map((item) => {
            if (item.to === '/account' && !isAuthenticated) return null
            if (
              item.to === '/login' &&
              (isAuthenticated || isAuthLoading || status === 'error')
            ) {
              return null
            }

            return (
              <Link
                key={item.to}
                to={item.to}
                onClick={onClose}
                className="flex items-center justify-between border-b border-outline-variant py-gutter-sm font-label text-label-lg text-on-surface transition-colors duration-state-change last:border-b-0 hover:text-dusty-pink-deep"
              >
                <span>{item.label}</span>
                <Icon
                  icon={ArrowLeft}
                  size="sm"
                  className="text-on-surface-muted"
                />
              </Link>
            )
          })}
        </div>
      </nav>
    </Modal>
  )
}
