import { ShoppingBag, Trash2 } from 'lucide-react'
import { ProductCard } from '@/features/catalog/components/ProductCard'
import { Button } from '@/shared/ui/Button'
import { Icon } from '@/shared/ui/Icon'
import type { WishlistItem, WishlistItemActions } from '../types'

export interface WishlistItemCardProps extends WishlistItemActions {
  item: WishlistItem
}

export function WishlistItemCard({
  item,
  onRemove,
  onMoveToCart,
}: WishlistItemCardProps) {
  return (
    <div className="flex h-full flex-col gap-gutter-xs">
      <div className="flex-1">
        <ProductCard product={item.product} />
      </div>

      <div className="grid grid-cols-1 gap-gutter-xs lg:grid-cols-2">
        <Button
          variant="secondary"
          size="sm"
          fullWidth
          disabled={!onMoveToCart}
          aria-label={`افزودن ${item.product.title} به سبد خرید`}
          leadingIcon={<Icon icon={ShoppingBag} size="sm" />}
          onClick={() => onMoveToCart?.(item)}
        >
          افزودن به سبد
        </Button>

        <Button
          variant="ghost"
          size="sm"
          fullWidth
          disabled={!onRemove}
          aria-label={`حذف ${item.product.title} از علاقه‌مندی‌ها`}
          leadingIcon={<Icon icon={Trash2} size="sm" />}
          onClick={() => onRemove?.(item)}
        >
          حذف
        </Button>
      </div>
    </div>
  )
}
