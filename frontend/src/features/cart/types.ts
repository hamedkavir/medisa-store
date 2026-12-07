import type { CatalogProduct } from '@/features/catalog/types'

export interface CartItem {
  id: string
  variantId: string
  product: CatalogProduct
  quantity: number
  selectedColor?: string
  selectedSize?: string
  maxQuantity?: number
  unitPriceToman: number
  lineTotalToman: number
}

export interface CartItemActions {
  onQuantityChange?: (item: CartItem, quantity: number) => void
  onRemove?: (item: CartItem) => void
}

export interface CartTotals {
  itemCount: number
  subtotal: number
  discount: number
  payable: number
}

export type CartLoadState =
  | { status: 'loading' }
  | { status: 'error' }
  | { status: 'unavailable' }
  | { status: 'success'; items: CartItem[] }
