import { useState } from 'react'
import { ArrowUpLeft } from 'lucide-react'
import { Link } from 'react-router'
import { formatNumberFa, formatToman } from '@/shared/lib/format'
import { ResilientImage } from '@/shared/ui/ResilientImage'
import type { CatalogProduct } from '../types'

export interface ProductCardProps {
  product: CatalogProduct
}

export function ProductCard({ product }: ProductCardProps) {
  const [imageIndex, setImageIndex] = useState(0)
  const imageSources = Array.from(
    new Set(
      [product.image, ...(product.gallery ?? []).map((image) => image.src)].filter(
        (src): src is string => Boolean(src),
      ),
    ),
  )
  const currentImage = imageSources[imageIndex] ?? null
  const hoverImage = imageSources.find((src, index) => index > 0 && src !== currentImage)
  const currentGalleryImage = product.gallery?.find((image) => image.src === currentImage)
  const isAvailable = product.isAvailable !== false
  const compareAtPrice =
    typeof product.compareAtPrice === 'number' &&
    Number.isFinite(product.compareAtPrice) &&
    product.compareAtPrice > product.price
      ? product.compareAtPrice
      : null
  const discountPercent =
    compareAtPrice !== null
      ? Math.round(((compareAtPrice - product.price) / compareAtPrice) * 100)
      : null

  return (
    <article className="flex h-full flex-col overflow-hidden border border-outline-variant bg-surface-white">
      <Link
        to={`/product/${product.slug}`}
        className="group flex h-full flex-col"
        aria-label={`مشاهده ${product.title}`}
      >
        <div className="media-frame relative aspect-[3/4] overflow-hidden bg-surface-container">
          <ResilientImage
            src={currentImage}
            alt={currentGalleryImage?.alt || product.title}
            fit="cover"
            className="image-zoom transition-opacity duration-500 group-hover:opacity-0"
            onError={() => setImageIndex((index) => Math.min(index + 1, imageSources.length - 1))}
          />

          {hoverImage ? (
            <ResilientImage
              src={hoverImage}
              alt={`${product.title} - نمای دوم`}
              fit="cover"
              className="absolute inset-0 opacity-0 transition-opacity duration-500 group-hover:opacity-100"
              containerClassName="absolute inset-0 opacity-0 transition-opacity duration-500 group-hover:opacity-100"
            />
          ) : null}

          {product.badge ? (
            <span className="absolute start-gutter-sm top-gutter-sm z-10 bg-soft-sage px-gutter-sm py-gutter-xs font-label text-label-sm text-on-soft-sage">
              {product.badge}
            </span>
          ) : null}

          {discountPercent !== null && discountPercent > 0 ? (
            <span className="absolute end-gutter-sm top-gutter-sm z-10 bg-dusty-pink px-2.5 py-1 font-label text-label-sm text-on-dusty-pink">
              {formatNumberFa(discountPercent)}٪ تخفیف
            </span>
          ) : null}

          {!isAvailable ? (
            <span className="absolute bottom-gutter-sm start-gutter-sm z-10 bg-surface/95 px-2.5 py-1 font-label text-label-sm text-on-surface-muted">
              ناموجود
            </span>
          ) : null}

          <span className="absolute inset-x-0 bottom-0 hidden translate-y-full items-center justify-between bg-surface/92 px-gutter-sm py-gutter-sm font-label text-label-md text-on-surface backdrop-blur-sm transition-transform duration-300 group-hover:translate-y-0 group-focus-within:translate-y-0 lg:flex">
            مشاهده محصول
            <ArrowUpLeft aria-hidden="true" size={14} />
          </span>
        </div>

        <div className="flex flex-1 flex-col justify-between gap-gutter-xs p-gutter-sm sm:p-gutter-md">
          <h3 className="line-clamp-2 font-title text-label-md leading-6 text-on-surface transition-colors group-hover:text-dusty-pink-deep sm:text-title-md">
            {product.title}
          </h3>
          {product.colors?.length ? (
            <div
              role="group"
              aria-label="رنگ‌های موجود"
              className="flex items-center gap-1.5"
            >
              {product.colors.slice(0, 3).map((color) => (
                <span
                  key={color.name}
                  role="img"
                  aria-label={color.name}
                  title={color.name}
                  className="size-3 rounded-full border border-outline-variant"
                  style={{ backgroundColor: color.swatch }}
                />
              ))}
            </div>
          ) : null}
          <div className="flex flex-wrap items-baseline gap-x-gutter-sm gap-y-1">
            <span className="font-label text-label-md text-on-surface tabular-nums sm:text-label-lg">
              {formatToman(product.price)}
            </span>
            {compareAtPrice !== null ? (
              <span className="font-body text-body-sm text-on-surface-muted line-through tabular-nums">
                {formatToman(compareAtPrice)}
              </span>
            ) : null}
          </div>
        </div>
      </Link>
    </article>
  )
}

export function ProductCardSkeleton() {
  return (
    <div aria-hidden="true" className="flex flex-col overflow-hidden border border-outline-variant bg-surface-white">
      <div className="aspect-[3/4] animate-pulse bg-surface-container" />
      <div className="flex flex-1 flex-col gap-gutter-xs p-gutter-sm sm:p-gutter-md">
        <div className="h-4 w-3/4 animate-pulse bg-surface-container-high" />
        <div className="h-3 w-1/2 animate-pulse bg-surface-container" />
      </div>
    </div>
  )
}
