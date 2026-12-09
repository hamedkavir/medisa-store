import { Badge } from '@/shared/ui/Badge'
import type { ProductDetail } from '../types'
import { ProductAvailabilityBadge } from './ProductAvailabilityBadge'
import { ProductPrice } from './ProductPrice'

export interface ProductSummaryProps {
  product: ProductDetail
}

export function ProductSummary({ product }: ProductSummaryProps) {
  return (
    <div className="flex flex-col gap-gutter-sm border-b border-outline-variant/70 pb-gutter-md">
      {product.badge ? (
        <div>
          <Badge variant="sage">{product.badge}</Badge>
        </div>
      ) : null}

      <h1 className="editorial-title text-headline-md text-on-surface lg:text-headline-lg-mobile">
        {product.title}
      </h1>

      {product.sku || product.variantName ? (
        <p className="font-body text-label-sm text-on-surface-muted">
          {product.variantName ? `مدل انتخاب‌شده: ${product.variantName}` : null}
          {product.variantName && product.sku ? ' · ' : null}
          {product.sku ? `کد کالا: ${product.sku}` : null}
        </p>
      ) : null}

      <ProductPrice price={product.price} compareAtPrice={product.compareAtPrice} />

      <div className="flex flex-wrap items-center gap-gutter-xs">
        <ProductAvailabilityBadge
          isAvailable={product.isAvailable}
          stockQuantity={product.stockQuantity}
        />
        {product.stockQuantity !== undefined && product.stockQuantity > 0 ? (
          <span className="font-body text-label-sm text-on-surface-muted">
            موجودی {product.stockQuantity.toLocaleString('fa-IR')} عدد
          </span>
        ) : null}
      </div>
    </div>
  )
}
