import type { CartItem } from '@/features/cart/types'

export type CheckoutStepId = 'customer' | 'address' | 'review' | 'payment'

export interface CheckoutAddress {
  id?: string
  label?: string
  recipientName: string
  phone: string
  province: string
  city: string
  district: string
  street: string
  postalCode?: string
  notes?: string
}

export interface ShippingMethod {
  id: string
  title: string
  description?: string
  price?: number
  estimatedDays?: string
}

export interface PaymentMethod {
  id: string
  title: string
  description?: string
}

export interface CheckoutData {
  items: CartItem[]
  currentStep?: CheckoutStepId
  savedAddresses?: CheckoutAddress[]
  selectedAddressId?: string
  shippingMethods?: ShippingMethod[]
  selectedShippingMethodId?: string
  paymentMethods?: PaymentMethod[]
  selectedPaymentMethodId?: string
}

export interface CheckoutActions {
  onAddressSelect?: (address: CheckoutAddress) => void
  onAddressSubmit?: (address: CheckoutAddress) => void
  onShippingMethodChange?: (method: ShippingMethod) => void
  onPaymentMethodChange?: (method: PaymentMethod) => void
  onPlaceOrder?: () => void
}

export type CheckoutLoadState =
  | { status: 'loading' }
  | { status: 'error' }
  | { status: 'unavailable' }
  | { status: 'success'; data: CheckoutData }
