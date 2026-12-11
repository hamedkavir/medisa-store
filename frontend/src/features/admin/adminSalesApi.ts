import { api } from '@/shared/lib/api'

export type AdminOrderStatus = 'placed' | 'confirmed' | 'preparing' | 'cancelled'
export type AdminPaymentMethod = 'online' | 'card_to_card' | 'cod'
export type AdminPaymentStatus =
  | 'pending'
  | 'initiating'
  | 'initiation_unknown'
  | 'initiated'
  | 'pending_review'
  | 'succeeded'
  | 'failed'
  | 'rejected'
  | 'expired'
  | 'cancelled'

export interface AdminOrderRow {
  id: string
  order_number: number
  customer_id: number
  warehouse_id: string
  payment_method: AdminPaymentMethod
  status: AdminOrderStatus
  subtotal_toman: number
  discount_toman: number
  shipping_toman: number
  tax_toman: number
  total_toman: number
  created_at: string
  updated_at: string
}

export interface AdminOrderDetail extends AdminOrderRow {
  confirmed_at: string | null
  cancelled_at: string | null
  cancellation_reason: string
  cancelled_by_id: number | null
}

export interface AdminOrderItem {
  id: string
  product_id: string
  variant_id: string
  product_name_snapshot: string
  brand_name_snapshot: string
  sku_snapshot: string
  variant_name_snapshot: string
  quantity: number
  unit_price_toman: number
  discount_toman: number
  line_total_toman: number
  created_at: string
}

export interface AdminOrderEvent {
  id: string
  event_type: string
  reason: string
  actor_id: number | null
  created_at: string
}

export interface AdminCustomerRow {
  id: number
  first_name: string
  last_name: string
  is_active: boolean
  date_joined: string
  phone_verified_at: string | null
}

export interface AdminCustomerDetail extends AdminCustomerRow {
  last_login: string | null
  phone_number?: string
}

export interface AdminCustomerAddress {
  id: number
  title: string
  recipient_first_name: string
  recipient_last_name: string
  recipient_phone: string
  province_name: string
  city_name: string
  postal_code: string
  district: string
  street: string
  plaque: string
  unit: string
  alley: string
  additional_info: string
  is_default: boolean
  created_at: string
  updated_at: string
}

export interface AdminPaymentRow {
  id: string
  order_id: string
  order_number: number
  payment_method: AdminPaymentMethod
  order_status: AdminOrderStatus
  attempt_number: number
  amount_toman: number
  status: AdminPaymentStatus
  gateway: string
  initiation_started_at: string | null
  verified_at: string | null
  created_at: string
  updated_at: string
}

export interface AdminPaymentEvent {
  id: string
  event_type: string
  outcome: string
  reason: string
  actor_id: number | null
  created_at: string
}

export interface AdminCardTransferRow {
  id: string
  payment_id: string
  order_id: string
  order_number: number
  review_status: 'pending' | 'approved' | 'rejected'
  approved: boolean | null
  created_at: string
  reviewed_at: string | null
}

export function cancelOrderAsStaff(orderId: string, reason: string) {
  return api<{ order: unknown; changed: boolean }>(`/staff/orders/${orderId}/cancel/`, {
    method: 'POST',
    body: { reason },
    guest: false,
  })
}

export function confirmCodOrder(orderId: string) {
  return api<{ order: unknown; changed: boolean }>(`/orders/${orderId}/cod/confirm/`, {
    method: 'POST',
    guest: false,
  })
}

export function resolveAmbiguousPayment(paymentId: string, payload: { reason: string; evidence_reference: string }) {
  return api<{ payment_id: string; status: AdminPaymentStatus; changed: boolean }>(
    `/staff/payments/${paymentId}/resolve-no-transaction/`,
    { method: 'POST', body: payload, guest: false },
  )
}

export function reviewCardTransfer(submissionId: string, payload: { approved: boolean; reason: string }) {
  return api<{ submission_id: string; approved: boolean; changed: boolean }>(
    `/staff/card-transfer-submissions/${submissionId}/review/`,
    { method: 'POST', body: payload, guest: false },
  )
}


export function recordCodCollection(
  paymentId: string,
  payload: { amount_toman: number; collected_at: string },
  idempotencyKey: string,
) {
  return api<{ collection_id: string; amount_toman: number; created: boolean }>(
    `/staff/payments/${paymentId}/cod-collections/`,
    { method: 'POST', body: payload, guest: false, headers: { 'Idempotency-Key': idempotencyKey } },
  )
}
