import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { getCart } from '@/shared/lib/storefront-api'
import {
  CART_UPDATED_EVENT,
  CartCountContext,
  getItemCount,
} from './cart-count-context'

export function CartCountProvider({ children }: { children: ReactNode }) {
  const [itemCount, setItemCount] = useState(0)

  useEffect(() => {
    let active = true

    getCart()
      .then((cart) => {
        if (active) setItemCount(getItemCount(cart))
      })
      .catch(() => {
        if (active) setItemCount(0)
      })

    function handleCartUpdate(event: Event) {
      const customEvent = event as CustomEvent<Parameters<typeof getItemCount>[0]>
      setItemCount(getItemCount(customEvent.detail))
    }

    window.addEventListener(CART_UPDATED_EVENT, handleCartUpdate)

    return () => {
      active = false
      window.removeEventListener(CART_UPDATED_EVENT, handleCartUpdate)
    }
  }, [])

  return (
    <CartCountContext.Provider value={{ itemCount }}>
      {children}
    </CartCountContext.Provider>
  )
}
