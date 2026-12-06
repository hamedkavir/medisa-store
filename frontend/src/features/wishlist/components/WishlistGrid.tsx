import type { WishlistItem, WishlistItemActions } from '../types'
import { WishlistItemCard } from './WishlistItemCard'

export interface WishlistGridProps extends WishlistItemActions {
  items: WishlistItem[]
}

export function WishlistGrid({
  items,
  onRemove,
  onMoveToCart,
}: WishlistGridProps) {
  return (
    <div className="grid grid-cols-2 gap-gutter-sm sm:grid-cols-3 sm:gap-gutter-md xl:grid-cols-4">
      {items.map((item) => (
        <WishlistItemCard
          key={item.id}
          item={item}
          onRemove={onRemove}
          onMoveToCart={onMoveToCart}
        />
      ))}
    </div>
  )
}
