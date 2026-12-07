import { Trash2 } from 'lucide-react'
import { Link } from 'react-router'
import { QuantitySelector } from '@/features/product/components/QuantitySelector'
import { formatToman } from '@/shared/lib/format'
import { Badge } from '@/shared/ui/Badge'
import { Icon } from '@/shared/ui/Icon'
import { ResilientImage } from '@/shared/ui/ResilientImage'
import type { CartItem } from '../types'

export interface CartItemRowProps {
  item: CartItem
  onQuantityChange?: (quantity: number) => void
  onRemove?: () => void
}

export function CartItemRow({
  item,
  onQuantityChange,
  onRemove,
}: CartItemRowProps) {
  const unavailable =
    item.product.isAvailable === false ||
    (item.maxQuantity !== undefined && item.maxQuantity <= 0)
  const compareAtPrice =
    typeof item.product.compareAtPrice === 'number' &&
    item.product.compareAtPrice > item.product.price
      ? item.product.compareAtPrice
      : null
  const quantity = Math.max(1, item.quantity)
  const lineTotal = item.lineTotalToman ?? item.product.price * quantity
  const compareLineTotal =
    compareAtPrice !== null ? compareAtPrice * quantity : null
  const maxQuantity = Math.max(quantity, item.maxQuantity ?? quantity)

  const variantParts: string[] = []
  if (item.selectedColor) variantParts.push(`رنگ: ${item.selectedColor}`)
  if (item.selectedSize) variantParts.push(`سایز: ${item.selectedSize}`)
  const variantText = variantParts.join(' • ')

  return (
    <article className="flex flex-col gap-gutter-md rounded-sm border border-outline-variant bg-surface-white p-gutter-md sm:flex-row sm:items-center sm:justify-between lg:p-gutter-lg">
      <div className="flex min-w-0 items-start gap-gutter-md">
        <Link
          to={`/product/${item.product.slug}`}
          aria-label={`مشاهده ${item.product.title}`}
          className="block w-20 shrink-0 overflow-hidden rounded-sm border border-outline-variant sm:w-24"
        >
          <div className="aspect-[3/4]">
            <ResilientImage
              src={item.product.image}
              alt={item.product.title}
              fit="cover"
            />
          </div>
        </Link>

        <div className="flex min-w-0 flex-col gap-gutter-xs">
          <div className="flex flex-wrap items-center gap-gutter-xs">
            <Link
              to={`/product/${item.product.slug}`}
              className="font-title text-title-md text-on-surface transition-colors duration-state-change hover:text-dusty-pink-deep"
            >
              {item.product.title}
            </Link>

            {unavailable ? <Badge variant="neutral">ناموجود</Badge> : null}
          </div>

          {variantText ? (
            <p className="font-body text-body-sm text-on-surface-muted">
              {variantText}
            </p>
          ) : null}

          <div className="flex flex-wrap items-baseline gap-gutter-sm">
            <span className="font-label text-label-lg text-on-surface tabular-nums">
              {formatToman(lineTotal)}
            </span>

            {compareLineTotal !== null ? (
              <span className="font-body text-body-sm text-on-surface-muted line-through tabular-nums">
                {formatToman(compareLineTotal)}
              </span>
            ) : null}

            {quantity > 1 ? (
              <span className="font-body text-body-sm text-on-surface-muted">
                قیمت واحد: {formatToman(item.unitPriceToman ?? item.product.price)}
              </span>
            ) : null}
          </div>
        </div>
      </div>

      <div className="flex items-center justify-between gap-gutter-md sm:justify-end">
        <QuantitySelector
          value={quantity}
          max={maxQuantity}
          onChange={(nextQuantity) => onQuantityChange?.(item.maxQuantity !== undefined && item.maxQuantity < quantity ? Math.min(nextQuantity, item.maxQuantity) : nextQuantity)}
          disabled={!onQuantityChange || unavailable}
        />

        <button
          type="button"
          aria-label={`حذف ${item.product.title} از سبد خرید`}
          disabled={!onRemove}
          onClick={onRemove}
          className="inline-flex items-center gap-gutter-xs rounded-sm px-gutter-sm py-gutter-xs font-label text-label-md text-error transition-colors duration-state-change hover:bg-error-container disabled:cursor-not-allowed disabled:opacity-40"
        >
          <Icon icon={Trash2} size="sm" />
          حذف
        </button>
      </div>
    </article>
  )
}
