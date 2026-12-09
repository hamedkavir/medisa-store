import { useId } from 'react'
import { formatToman } from '@/shared/lib/format'
import { useSiteFooterVisible } from '@/shared/lib/use-site-footer-visible'
import { Button } from '@/shared/ui/Button'
import { calculateCartTotals } from '../cart-calculations'
import type { CartItem } from '../types'

export interface MobileCheckoutBarProps {
  items: CartItem[]
  onCheckout?: () => void
}

export function MobileCheckoutBar({
  items,
  onCheckout,
}: MobileCheckoutBarProps) {
  const noteId = useId()
  const totals = calculateCartTotals(items)
  const footerVisible = useSiteFooterVisible()

  if (footerVisible) return null

  return (
    <div className="fixed inset-x-0 bottom-[calc(4.25rem+env(safe-area-inset-bottom))] z-30 flex items-center justify-between gap-gutter-md border-t border-outline-variant bg-surface/95 p-gutter-md backdrop-blur-xl lg:hidden">
      <div className="flex shrink-0 flex-col">
        <span className="font-body text-body-sm text-on-surface-muted">
          قابل پرداخت
        </span>
        <span className="font-title text-title-md text-on-surface tabular-nums">
          {formatToman(totals.payable)}
        </span>
      </div>

      <Button
        size="lg"
        className="flex-1"
        disabled={!onCheckout}
        aria-describedby={!onCheckout ? noteId : undefined}
        onClick={onCheckout}
      >
        تکمیل خرید
      </Button>

      {!onCheckout ? (
        <span id={noteId} className="sr-only">
          تکمیل خرید هنوز فعال نشده است.
        </span>
      ) : null}
    </div>
  )
}
