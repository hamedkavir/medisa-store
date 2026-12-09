import { ArrowUp } from 'lucide-react'
import { Link } from 'react-router'
import { footerHelpNavigation, footerStoreNavigation } from './navigation'
import type { NavigationItem } from './navigation'

const footerLinkClasses =
  'flex min-h-10 w-fit items-center font-body text-body-sm text-on-primary/70 transition-colors duration-200 hover:text-on-primary focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-on-primary'

function FooterColumn({ title, items }: { title: string; items: NavigationItem[] }) {
  return (
    <div className="flex flex-col gap-gutter-sm">
      <h3 className="font-label text-label-sm text-on-primary/65">{title}</h3>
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
    <footer data-site-footer className="bg-primary pb-[calc(4.25rem+env(safe-area-inset-bottom))] text-on-primary lg:pb-0">
      <div className="container-editorial py-12 lg:py-16">
        <div className="grid grid-cols-2 gap-x-gutter-lg gap-y-gutter-xl border-b border-white/15 pb-gutter-xl md:grid-cols-[1.4fr_1fr_1fr_1fr] md:gap-gutter-lg md:pb-section">
          <div className="col-span-2 flex flex-col gap-gutter-sm md:col-span-1 md:gap-gutter-md">
            <Link to="/" aria-label="مدیسا، صفحه اصلی" className="w-fit">
              <span dir="ltr" className="editorial-serif text-[34px] leading-none tracking-[0.24em] text-on-primary">
                MEDISA
              </span>
            </Link>
            <p className="max-w-sm font-headline text-title-lg leading-snug text-on-primary">
              «استایل تو، امضای تو»
            </p>
            <p className="max-w-sm font-body text-body-sm leading-6 text-on-primary/70">
              مدیسا؛ پوشاک و اکسسوری زنانه برای استایل روزمره و مناسبتی.
            </p>
          </div>

          <FooterColumn title="فروشگاه" items={footerStoreNavigation} />
          <FooterColumn title="سفارش و خرید" items={footerHelpNavigation} />

          <div className="col-span-2 flex flex-col gap-gutter-sm md:col-span-1">
            <h3 className="font-label text-label-sm text-on-primary/65">حساب کاربری</h3>
            <ul className="grid grid-cols-2 gap-x-gutter-lg gap-y-gutter-xs md:flex md:flex-col">
              <li><Link to="/login" className={footerLinkClasses}>ورود</Link></li>
              <li><Link to="/account" className={footerLinkClasses}>حساب من</Link></li>
              <li><Link to="/wishlist" className={footerLinkClasses}>علاقه‌مندی‌ها</Link></li>
              <li><Link to="/cart" className={footerLinkClasses}>سبد خرید</Link></li>
            </ul>
          </div>
        </div>

        <div className="flex flex-col items-start justify-between gap-gutter-sm pt-gutter-md sm:flex-row sm:items-center">
          <p className="font-body text-[11px] leading-5 text-on-primary/65">
            تمامی حقوق برای برند مدیسا (MEDISA) محفوظ است © ۱۴۰۵
          </p>
          <button
            type="button"
            onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}
            className="inline-flex min-h-10 items-center gap-gutter-xs font-label text-label-sm text-on-primary/70 transition-colors hover:text-on-primary focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-on-primary"
          >
            بازگشت به بالا
            <ArrowUp aria-hidden="true" size={13} />
          </button>
        </div>
      </div>
    </footer>
  )
}
