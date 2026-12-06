import type { ProductDetail } from '../types'
import { ProductOptions } from './ProductOptions'
import { ProductPurchaseActions } from './ProductPurchaseActions'
import { ProductSummary } from './ProductSummary'
import { QuantitySelector } from './QuantitySelector'

export interface ProductPurchasePanelProps {
  product: ProductDetail
  selectedColor: string
  selectedSize: string
  quantity: number
  maxQuantity: number
  inStock: boolean
  canPurchase: boolean
  onColorChange: (value: string) => void
  onSizeChange: (value: string) => void
  onQuantityChange: (value: number) => void
  onAddToCart?: () => void
}

export function ProductPurchasePanel({
  product,
  selectedColor,
  selectedSize,
  quantity,
  maxQuantity,
  inStock,
  canPurchase,
  onColorChange,
  onSizeChange,
  onQuantityChange,
  onAddToCart,
}: ProductPurchasePanelProps) {
  const hasOptions =
    Boolean(product.colors?.length) || Boolean(product.sizes?.length)

  return (
    <div className="flex flex-col gap-gutter-lg rounded-sm border border-outline-variant bg-surface-white p-gutter-lg lg:p-gutter-xl">
      <ProductSummary product={product} />

      {hasOptions ? (
        <ProductOptions
          colors={product.colors}
          sizes={product.sizes}
          selectedColor={selectedColor}
          selectedSize={selectedSize}
          onColorChange={onColorChange}
          onSizeChange={onSizeChange}
          disabled={!inStock}
        />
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
