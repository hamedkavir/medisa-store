import { useId } from 'react'
import { calculateCartTotals } from '@/features/cart/cart-calculations'
import type { CartItem } from '@/features/cart/types'
import { formatNumberFa, formatToman } from '@/shared/lib/format'
import { Button } from '@/shared/ui/Button'

export interface CheckoutOrderSummaryProps {
  items: CartItem[]
  shippingPrice?: number
  isPlacingOrder?: boolean
  onPlaceOrder?: () => void
}

export function CheckoutOrderSummary({
  items,
  shippingPrice,
  isPlacingOrder = false,
  onPlaceOrder,
}: CheckoutOrderSummaryProps) {
  const titleId = useId()
  const noteId = useId()
  const totals = calculateCartTotals(items)
  const total = totals.payable + (shippingPrice ?? 0)

  return (
    <section
      aria-labelledby={titleId}
      className="flex flex-col gap-gutter-md rounded-sm border border-outline-variant bg-surface-white p-gutter-lg"
    >
      <h2 id={titleId} className="font-title text-title-lg text-on-surface">
        بازبینی و پرداخت
      </h2>

      <div className="flex flex-col gap-gutter-sm border-t border-outline-variant pt-gutter-md">
        <div className="flex items-center justify-between font-body text-body-md">
          <span className="text-on-surface-muted">
            جمع کالاها ({formatNumberFa(totals.itemCount)} کالا)
          </span>
          <span className="text-on-surface tabular-nums">
            {formatToman(totals.subtotal)}
          </span>
        </div>

        {totals.discount > 0 ? (
          <div className="flex items-center justify-between font-body text-body-md text-dusty-pink-deep">
            <span>تخفیف کالاها</span>
            <span className="tabular-nums">
              − {formatToman(totals.discount)}
            </span>
          </div>
        ) : null}

        <div className="flex items-center justify-between font-body text-body-md">
          <span className="text-on-surface-muted">هزینه ارسال</span>
          <span className="text-on-surface-muted">
            {shippingPrice !== undefined
              ? formatToman(shippingPrice)
              : 'در مرحله پرداخت'}
          </span>
        </div>
      </div>

      <div className="flex items-center justify-between border-t border-outline-variant pt-gutter-md">
        <span className="font-title text-title-md text-on-surface">
          مبلغ قابل پرداخت
        </span>
        <span className="font-title text-title-lg text-on-surface tabular-nums">
          {formatToman(total)}
        </span>
      </div>

      <Button
        size="lg"
        fullWidth
        isLoading={isPlacingOrder}
        disabled={!onPlaceOrder || isPlacingOrder}
        aria-describedby={!onPlaceOrder ? noteId : undefined}
        onClick={onPlaceOrder}
      >
        تأیید و ادامه پرداخت
      </Button>

      <p
        id={noteId}
        className="font-body text-body-sm text-on-surface-muted text-center"
      >
        {onPlaceOrder
          ? 'هزینه ارسال و روش پرداخت پس از انتخاب نهایی اعمال می‌شود.'
          : 'ثبت سفارش و پرداخت پس از اتصال فروشگاه فعال می‌شود.'}
      </p>
    </section>
  )
}
