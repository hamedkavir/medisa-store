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
}: ProductPurchasePanelProps) {
  const hasOptions = product.variants.length > 1

  return (
    <div className="flex flex-col gap-gutter-lg rounded-sm border border-outline-variant bg-surface-white p-gutter-lg lg:p-gutter-xl">
      <ProductSummary product={product} />

      {hasOptions ? (
        <label className="flex flex-col gap-gutter-xs font-label text-label-md text-on-surface">
          مدل محصول
          <select aria-label="انتخاب مدل محصول" value={selectedColor} onChange={(event) => onColorChange(event.target.value)} className="h-11 rounded-sm border border-outline-variant bg-surface-white px-gutter-sm" disabled={product.variants.every((variant) => variant.available_quantity <= 0)}>
            {product.variants.map((variant) => <option key={variant.id} value={variant.id} disabled={variant.available_quantity <= 0}>{variant.name || variant.sku}{variant.available_quantity <= 0 ? ' — ناموجود' : ''}</option>)}
          </select>
        </label>
      ) : null}

      <div className="flex flex-col gap-gutter-sm border-t border-outline-variant pt-gutter-md">
        <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
          <span className="font-label text-label-md text-on-surface">
            تعداد
          </span>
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
      </div>
    </div>
  )
}
