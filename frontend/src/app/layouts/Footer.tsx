import { Link } from 'react-router'
import {
  footerHelpNavigation,
  footerStoreNavigation,
} from './navigation'
import type { NavigationItem } from './navigation'

const footerLinkClasses =
  'w-fit font-body text-body-sm text-outline-variant transition-colors duration-state-change hover:text-on-primary'

function FooterColumn({
  title,
  items,
}: {
  title: string
  items: NavigationItem[]
}) {
  return (
    <div className="flex flex-col gap-gutter-sm">
      <h3 className="font-title text-title-md text-on-primary">{title}</h3>
      <ul className="flex flex-col gap-gutter-xs">
        {items.map((item) => (
          <li key={item.to}>
            <Link to={item.to} className={footerLinkClasses}>
              {item.label}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}

export function Footer() {
  return (
    <footer className="hidden bg-primary text-on-primary lg:block">
      <div className="mx-auto grid max-w-7xl grid-cols-4 gap-gutter-xl px-page-margin py-section">
        <div className="flex flex-col gap-gutter-sm">
          <Link
            to="/"
            aria-label="مدیسا، صفحه اصلی"
            className="w-fit"
          >
            <span
              dir="ltr"
              className="font-brand text-brand-wordmark uppercase tracking-widest text-on-primary"
            >
              MEDISA
            </span>
          </Link>
          <p className="font-body text-body-sm text-outline-variant">
            «استایل تو، امضای تو»
          </p>
          <p className="max-w-xs font-body text-body-sm text-outline-variant">
            فروشگاه پوشاک زنانه مدیسا؛ انتخاب‌های ساده و باکیفیت برای استایل
            روزمره و مناسبتی.
          </p>
        </div>

        <FooterColumn title="فروشگاه" items={footerStoreNavigation} />
        <FooterColumn title="خدمات مشتریان" items={footerHelpNavigation} />

        <div className="flex flex-col gap-gutter-sm">
          <h3 className="font-title text-title-md text-on-primary">
            حساب کاربری
          </h3>
          <ul className="flex flex-col gap-gutter-xs">
            <li>
              <Link to="/login" className={footerLinkClasses}>
                ورود
              </Link>
            </li>
            <li>
              <Link to="/account" className={footerLinkClasses}>
                حساب من
              </Link>
            </li>
            <li>
              <Link to="/wishlist" className={footerLinkClasses}>
                علاقه‌مندی‌ها
              </Link>
            </li>
            <li>
              <Link to="/cart" className={footerLinkClasses}>
                سبد خرید
              </Link>
            </li>
          </ul>
        </div>
      </div>

      <div className="border-t border-outline px-page-margin py-gutter-md text-center">
        <p className="font-body text-body-sm text-outline-variant">
          تمامی حقوق برای برند مدیسا (MEDISA) محفوظ است © ۱۴۰۵
        </p>
      </div>
    </footer>
  )
}
