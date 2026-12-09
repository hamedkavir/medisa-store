import { createContext, useContext } from 'react'
import type { CartPayload } from '@/shared/lib/storefront-api'

export const CART_UPDATED_EVENT = 'medisa:cart-updated'

export const CartCountContext = createContext<{ itemCount: number }>({
  itemCount: 0,
})

export function getItemCount(cart: CartPayload) {
  return cart.items.reduce((total, item) => total + item.quantity, 0)
}

export function useCartCount() {
  return useContext(CartCountContext)
}

export function notifyCartUpdated(cart: CartPayload) {
  window.dispatchEvent(
    new CustomEvent<CartPayload>(CART_UPDATED_EVENT, { detail: cart }),
  )
}
