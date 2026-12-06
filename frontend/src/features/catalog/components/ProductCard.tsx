import { Link } from 'react-router'
import { formatToman } from '@/shared/lib/format'
import { Badge } from '@/shared/ui/Badge'
import { ResilientImage } from '@/shared/ui/ResilientImage'
import type { CatalogProduct } from '../types'

export interface ProductCardProps {
  product: CatalogProduct
}

export function ProductCard({ product }: ProductCardProps) {
  const isAvailable = product.isAvailable !== false
  const compareAtPrice =
    typeof product.compareAtPrice === 'number' &&
    product.compareAtPrice > product.price
      ? product.compareAtPrice
      : null
  const badge = !isAvailable ? 'ناموجود' : product.badge

  return (
    <article className="h-full">
      <Link
        to={`/product/${product.slug}`}
        className="group flex h-full flex-col overflow-hidden rounded-sm border border-outline-variant bg-surface-white transition-colors duration-state-change hover:border-primary"
      >
        <div className="relative aspect-[3/4] overflow-hidden bg-surface-container">
          <ResilientImage
            src={product.image}
            alt={product.title}
            className="transition-transform duration-surface-enter group-hover:scale-[1.02]"
          />

          {badge ? (
            <Badge
              variant={isAvailable ? 'sage' : 'neutral'}
              className="absolute right-gutter-sm top-gutter-sm z-10"
            >
              {badge}
            </Badge>
          ) : null}
        </div>

        <div className="flex flex-1 flex-col justify-between gap-gutter-sm p-gutter-sm md:p-gutter-md">
          <h3 className="line-clamp-2 font-title text-title-md text-on-surface">
            {product.title}
          </h3>

          <div className="flex flex-col gap-gutter-xs">
            {product.colors?.length ? (
              <div
                role="group"
                aria-label="رنگ‌های موجود"
                className="flex flex-wrap items-center gap-gutter-xs"
              >
                {product.colors.slice(0, 4).map((color) => (
                  <span
                    key={color.name}
                    role="img"
                    aria-label={color.name}
                    title={color.name}
                    className="size-3.5 rounded-full border border-outline-variant"
                    style={{ backgroundColor: color.swatch }}
                  />
                ))}
                {product.colors.length > 4 ? (
                  <span className="font-label text-label-sm text-on-surface-muted">
                    +{product.colors.length - 4}
                  </span>
                ) : null}
              </div>
            ) : null}

            <div className="flex flex-wrap items-baseline gap-gutter-sm">
              <span className="font-label text-label-lg text-on-surface tabular-nums">
                {formatToman(product.price)}
              </span>
              {compareAtPrice !== null ? (
                <span className="font-body text-body-sm text-on-surface-muted line-through tabular-nums">
                  {formatToman(compareAtPrice)}
                </span>
              ) : null}
            </div>
          </div>
        </div>
      </Link>
    </article>
  )
}

export function ProductCardSkeleton() {
  return (
    <div
      aria-hidden="true"
      className="overflow-hidden rounded-sm border border-outline-variant bg-surface-white"
    >
      <div className="aspect-[3/4] animate-pulse bg-surface-container" />
      <div className="flex flex-col gap-gutter-sm p-gutter-sm md:p-gutter-md">
        <div className="h-4 w-3/4 animate-pulse rounded-sm bg-surface-container-high" />
        <div className="h-3 w-1/2 animate-pulse rounded-sm bg-surface-container" />
      </div>
    </div>
  )
}
