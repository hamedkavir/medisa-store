import { formatToman, toPersianDigits } from '@/shared/lib/format'
import { Badge } from '@/shared/ui/Badge'

export interface ProductPriceProps {
  price: number
  compareAtPrice?: number
}

export function ProductPrice({ price, compareAtPrice }: ProductPriceProps) {
  const compareAtPriceValue =
    typeof compareAtPrice === 'number' && compareAtPrice > price
      ? compareAtPrice
      : null
  const discountPercent =
    compareAtPriceValue !== null
      ? Math.round(((compareAtPriceValue - price) / compareAtPriceValue) * 100)
      : 0

  return (
    <div className="flex flex-wrap items-baseline gap-gutter-sm">
      <span className="font-title text-title-lg text-on-surface tabular-nums lg:text-headline-md">
        {formatToman(price)}
      </span>

      {compareAtPriceValue !== null ? (
        <span className="font-body text-body-sm text-on-surface-muted line-through tabular-nums lg:text-body-md">
          {formatToman(compareAtPriceValue)}
        </span>
      ) : null}

      {discountPercent > 0 ? (
        <Badge variant="rose">{`${toPersianDigits(discountPercent)}٪ تخفیف`}</Badge>
      ) : null}
    </div>
  )
}
