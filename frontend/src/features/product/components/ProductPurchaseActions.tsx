import { useId } from 'react'
import { ShoppingBag } from 'lucide-react'
import { Button } from '@/shared/ui/Button'
import { Icon } from '@/shared/ui/Icon'

export interface ProductPurchaseActionsProps {
  available: boolean
  canPurchase: boolean
  onAddToCart?: () => void
}

export function ProductPurchaseActions({
  available,
  canPurchase,
  onAddToCart,
}: ProductPurchaseActionsProps) {
  const noteId = useId()
  const note = !available
    ? 'این محصول در حال حاضر قابل خرید نیست.'
    : !onAddToCart
      ? 'افزودن به سبد خرید پس از اتصال فروشگاه فعال می‌شود.'
      : !canPurchase
        ? 'این ترکیب از گزینه‌ها در حال حاضر قابل خرید نیست.'
        : null

  return (
    <div className="flex flex-col gap-gutter-xs">
      <Button
        variant="rose"
        size="lg"
        fullWidth
        disabled={!available || !canPurchase || !onAddToCart}
        aria-describedby={note ? noteId : undefined}
        leadingIcon={<Icon icon={ShoppingBag} size="sm" />}
        onClick={onAddToCart}
      >
        {available ? 'افزودن به سبد خرید' : 'ناموجود'}
      </Button>

      {note ? (
        <p
          id={noteId}
          className="font-body text-body-sm text-on-surface-muted"
        >
          {note}
        </p>
      ) : null}
    </div>
  )
}
