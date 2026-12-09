import type { CartItem, CartTotals } from './types'

export function calculateCartTotals(items: CartItem[]): CartTotals {
  let itemCount = 0
  let subtotal = 0
  let discount = 0

  for (const item of items) {
    const quantity = Math.max(0, item.quantity)
    itemCount += quantity
    subtotal += item.lineTotalToman ?? item.product.price * quantity

    if (
      typeof item.product.compareAtPrice === 'number' &&
      item.product.compareAtPrice > item.product.price
    ) {
      discount +=
        (item.product.compareAtPrice - item.product.price) * quantity
    }
  }

  return {
    itemCount,
    subtotal,
    discount,
    payable: subtotal - discount,
  }
}
