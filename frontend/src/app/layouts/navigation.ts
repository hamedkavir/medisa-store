export interface NavigationItem {
  label: string
  to: string
  secondary?: boolean
}

export const primaryNavigation: NavigationItem[] = [
  { label: 'جدیدترین‌ها', to: '/catalog?sort=newest' },
  { label: 'پوشاک', to: '/catalog' },
]

export const accountNavigation: NavigationItem[] = [
  { label: 'حساب کاربری', to: '/account' },
  { label: 'سبد خرید', to: '/cart' },
  { label: 'علاقه‌مندی‌ها', to: '/wishlist' },
  { label: 'ورود', to: '/login' },
]

export const footerStoreNavigation: NavigationItem[] = [
  { label: 'جدیدترین‌ها', to: '/catalog?sort=newest' },
  { label: 'همه پوشاک', to: '/catalog' },
]

export const footerHelpNavigation: NavigationItem[] = [
  { label: 'سفارش‌های من', to: '/account' },
  { label: 'سبد خرید', to: '/cart' },
  { label: 'تکمیل خرید', to: '/checkout' },
  { label: 'شروع خرید', to: '/catalog' },
]
