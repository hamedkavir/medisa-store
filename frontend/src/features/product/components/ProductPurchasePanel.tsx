import { Heart } from 'lucide-react'
import type { ProductDetail } from '../types'
import { ProductPurchaseActions } from './ProductPurchaseActions'
import { ProductSummary } from './ProductSummary'
import { QuantitySelector } from './QuantitySelector'

export interface ProductPurchasePanelProps {
  product: ProductDetail
  selectedColor: string
  quantity: number
  maxQuantity: number
  inStock: boolean
  canPurchase: boolean
  onColorChange: (value: string) => void
  onQuantityChange: (value: number) => void
  onAddToCart?: () => void
  onWishlist?: () => void
}

export function ProductPurchasePanel({
  product,
  selectedColor,
  quantity,
  maxQuantity,
  inStock,
  canPurchase,
  onColorChange,
  onQuantityChange,
  onAddToCart,
  onWishlist,
}: ProductPurchasePanelProps) {
  const hasOptions = product.variants.length > 1

  return (
    <div className="flex flex-col gap-gutter-md rounded-md border border-outline-variant/80 bg-surface-white p-gutter-md shadow-sm sm:p-gutter-lg lg:gap-gutter-lg lg:p-gutter-xl">
      <ProductSummary product={product} />

      {hasOptions ? (
        <label className="flex flex-col gap-gutter-xs font-label text-label-md text-on-surface">
          مدل محصول
          <select
            aria-label="انتخاب مدل محصول"
            value={selectedColor}
            onChange={(event) => onColorChange(event.target.value)}
            className="h-12 rounded-sm border border-outline-variant bg-warm-ivory px-gutter-sm text-body-md outline-none transition focus:border-dusty-pink-deep"
            disabled={product.variants.every((variant) => variant.available_quantity <= 0)}
          >
            {product.variants.map((variant) => (
              <option key={variant.id} value={variant.id} disabled={variant.available_quantity <= 0}>
                {variant.name || variant.sku}{variant.available_quantity <= 0 ? ' — ناموجود' : ''}
              </option>
            ))}
          </select>
        </label>
      ) : null}

      <div className="flex flex-col gap-gutter-md border-t border-outline-variant/70 pt-gutter-md">
        <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
          <span className="font-label text-label-md text-on-surface">تعداد</span>
          <QuantitySelector
            value={quantity}
            max={maxQuantity}
            onChange={onQuantityChange}
            disabled={!inStock}
          />
        </div>

        <ProductPurchaseActions
          available={inStock}
          canPurchase={canPurchase}
          onAddToCart={onAddToCart}
        />

        <button
          type="button"
          onClick={onWishlist}
          className="flex h-11 items-center justify-center gap-2 rounded-sm border border-dusty-pink/70 bg-dusty-pink-tint font-label text-label-md text-dusty-pink-deep transition hover:bg-dusty-pink/30"
        >
          <Heart size={17} strokeWidth={1.7} />
          افزودن به علاقه‌مندی‌ها
        </button>
      </div>
    </div>
  )
}
