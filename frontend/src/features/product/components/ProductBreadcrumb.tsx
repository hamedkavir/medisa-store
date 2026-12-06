import { Link } from 'react-router'
import type { ProductCategory } from '../types'

export interface ProductBreadcrumbProps {
  category?: ProductCategory
  productTitle?: string
}

const linkClasses =
  'transition-colors duration-state-change hover:text-on-surface'

export function ProductBreadcrumb({
  category,
  productTitle,
}: ProductBreadcrumbProps) {
  const categoryTo = category?.group
    ? `/catalog?group=${encodeURIComponent(category.group)}`
    : '/catalog'

  return (
    <nav
      aria-label="مسیر صفحه"
      className="flex flex-wrap items-center gap-gutter-xs font-label text-label-md text-on-surface-muted"
    >
      <Link to="/" className={linkClasses}>
        خانه
      </Link>
      <span aria-hidden="true">/</span>
      <Link to="/catalog" className={linkClasses}>
        کاتالوگ
      </Link>

      {category ? (
        <>
          <span aria-hidden="true">/</span>
          <Link to={categoryTo} className={linkClasses}>
            {category.label}
          </Link>
        </>
      ) : null}

      <span aria-hidden="true">/</span>
      <span aria-current="page" className="text-on-surface">
        {productTitle ?? 'محصول'}
      </span>
    </nav>
  )
}
