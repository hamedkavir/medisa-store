import { useId } from 'react'
import { formatNumberFa, formatToman } from '@/shared/lib/format'
import { Button } from '@/shared/ui/Button'
import { calculateCartTotals } from '../cart-calculations'
import type { CartItem } from '../types'

export interface CartSummaryProps {
  items: CartItem[]
  onCheckout?: () => void
}

export function CartSummary({ items, onCheckout }: CartSummaryProps) {
  const titleId = useId()
  const noteId = useId()
  const totals = calculateCartTotals(items)

  return (
    <section
      aria-labelledby={titleId}
      className="flex flex-col gap-gutter-md rounded-sm border border-outline-variant bg-surface-white p-gutter-lg"
    >
      <h2
        id={titleId}
        className="font-title text-title-lg text-on-surface"
      >
        خلاصه سفارش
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
          <span className="text-on-surface-muted">در مرحله پرداخت</span>
        </div>
      </div>

      <div className="flex items-center justify-between border-t border-outline-variant pt-gutter-md">
        <span className="font-title text-title-md text-on-surface">
          مبلغ کالاها
        </span>
        <span className="font-title text-title-lg text-on-surface tabular-nums">
          {formatToman(totals.payable)}
        </span>
      </div>

      <Button
        size="lg"
        fullWidth
        disabled={!onCheckout}
        aria-describedby={!onCheckout ? noteId : undefined}
        onClick={onCheckout}
      >
        ادامه و تکمیل خرید
      </Button>

      <p
        id={noteId}
        className="font-body text-body-sm text-on-surface-muted text-center"
      >
        {onCheckout
          ? 'هزینه ارسال در مرحله پرداخت محاسبه می‌شود.'
          : 'تکمیل خرید پس از اتصال فروشگاه فعال می‌شود.'}
      </p>
    </section>
  )
}
