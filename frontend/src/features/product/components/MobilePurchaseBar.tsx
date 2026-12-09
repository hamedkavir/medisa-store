import { useId } from 'react'
import { ShoppingBag } from 'lucide-react'
import { formatToman } from '@/shared/lib/format'
import { useSiteFooterVisible } from '@/shared/lib/use-site-footer-visible'
import { Button } from '@/shared/ui/Button'
import { Icon } from '@/shared/ui/Icon'
import type { ProductDetail } from '../types'

export interface MobilePurchaseBarProps {
  product: ProductDetail
  canPurchase: boolean
  onAddToCart?: () => void
}

export function MobilePurchaseBar({
  product,
  canPurchase,
  onAddToCart,
}: MobilePurchaseBarProps) {
  const noteId = useId()
  const footerVisible = useSiteFooterVisible()
  const note = !onAddToCart
    ? 'افزودن به سبد خرید هنوز فعال نشده است.'
    : !canPurchase
      ? 'این ترکیب از گزینه‌ها در حال حاضر قابل خرید نیست.'
      : null
  const compareAtPrice =
    typeof product.compareAtPrice === 'number' &&
    product.compareAtPrice > product.price
      ? product.compareAtPrice
      : null

  if (footerVisible) return null

  return (
    <div className="fixed inset-x-0 bottom-[calc(4.25rem+env(safe-area-inset-bottom))] z-30 flex items-center gap-gutter-sm border-t border-outline-variant bg-surface/95 p-gutter-md backdrop-blur-xl md:hidden">
      <div className="flex shrink-0 flex-col">
        <span className="font-label text-label-lg text-on-surface tabular-nums">
          {formatToman(product.price)}
        </span>
        {compareAtPrice !== null ? (
          <span className="font-body text-body-sm text-on-surface-muted line-through tabular-nums">
            {formatToman(compareAtPrice)}
          </span>
        ) : null}
      </div>

      <Button
        variant="rose"
        size="lg"
        fullWidth
        disabled={!canPurchase || !onAddToCart}
        aria-describedby={note ? noteId : undefined}
        leadingIcon={<Icon icon={ShoppingBag} size="sm" />}
        onClick={onAddToCart}
      >
        افزودن به سبد خرید
      </Button>

      {note ? (
        <span id={noteId} className="sr-only">
          {note}
        </span>
      ) : null}
    </div>
  )
}
