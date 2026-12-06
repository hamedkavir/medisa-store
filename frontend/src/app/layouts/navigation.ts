export interface NavigationItem {
  label: string
  to: string
  secondary?: boolean
}

export const primaryNavigation: NavigationItem[] = [
  { label: 'جدیدترین‌ها', to: '/catalog?sort=newest' },
  { label: 'پوشاک', to: '/catalog' },
  { label: 'مانتو و کت', to: '/catalog?group=outerwear' },
  { label: 'اکسسوری', to: '/catalog?group=accessories' },
  { label: 'تخفیف‌ها', to: '/catalog?group=sale' },
  {
    label: 'پیراهن و بلوز',
    to: '/catalog?group=tops',
    secondary: true,
  },
  {
    label: 'شلوار و دامن',
    to: '/catalog?group=bottoms',
    secondary: true,
  },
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
  { label: 'اکسسوری', to: '/catalog?group=accessories' },
  { label: 'تخفیف‌های ویژه', to: '/catalog?group=sale' },
]

export const footerHelpNavigation: NavigationItem[] = [
  { label: 'سفارش‌های من', to: '/account' },
  { label: 'سبد خرید', to: '/cart' },
  { label: 'تکمیل خرید', to: '/checkout' },
  { label: 'شروع خرید', to: '/catalog' },
]
