import { Badge } from '@/shared/ui/Badge'
import type { ProductDetail } from '../types'
import { ProductAvailabilityBadge } from './ProductAvailabilityBadge'
import { ProductPrice } from './ProductPrice'

export interface ProductSummaryProps {
  product: ProductDetail
}

export function ProductSummary({ product }: ProductSummaryProps) {
  return (
    <div className="flex flex-col gap-gutter-sm border-b border-outline-variant pb-gutter-md">
      <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
        <div className="flex flex-wrap items-center gap-gutter-sm">
          <ProductAvailabilityBadge
            isAvailable={product.isAvailable}
            stockQuantity={product.stockQuantity}
          />

          {product.stockQuantity !== undefined ? (
            <span className="font-body text-body-sm text-on-surface-muted">
              موجودی: {product.stockQuantity.toLocaleString('fa-IR')} عدد
            </span>
          ) : null}
        </div>

        {product.sku ? (
          <span className="font-body text-body-sm text-on-surface-muted tabular-nums">
            کد کالا: {product.sku}
          </span>
        ) : null}
      </div>

      <h1 className="font-headline text-headline-lg-mobile text-on-surface text-balance lg:text-headline-md">
        {product.title}
      </h1>

      {product.variantName ? (
        <p className="font-body text-body-sm text-on-surface-muted">
          مدل: {product.variantName}
        </p>
      ) : null}

      {product.badge ? (
        <div>
          <Badge variant="sage">{product.badge}</Badge>
        </div>
      ) : null}

      {product.description ? (
        <p className="font-body text-body-md text-on-surface-muted text-pretty">
          {product.description}
        </p>
      ) : null}

      <div className="mt-gutter-xs">
        <ProductPrice
          price={product.price}
          compareAtPrice={product.compareAtPrice}
        />
      </div>
    </div>
  )
}
