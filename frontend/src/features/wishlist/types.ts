import type { CatalogProduct } from '@/features/catalog/types'

export interface WishlistItem {
  id: string
  product: CatalogProduct
}

export interface WishlistItemActions {
  onRemove?: (item: WishlistItem) => void
  onMoveToCart?: (item: WishlistItem) => void
}

export type WishlistLoadState =
  | { status: 'loading' }
  | { status: 'error' }
  | { status: 'unavailable' }
  | { status: 'success'; items: WishlistItem[] }
