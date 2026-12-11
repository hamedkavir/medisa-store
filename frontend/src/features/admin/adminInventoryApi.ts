import { api, apiList } from '@/shared/lib/api'

const INV = '/admin/inventory'

export type StockCondition = 'sellable' | 'quarantine' | 'damaged'
export type StockMovementType =
  | 'opening'
  | 'receipt'
  | 'sale'
  | 'return'
  | 'transfer_out'
  | 'transfer_in'
  | 'status_change'
  | 'adjustment'
  | 'disposal'
export type TransferStatus = 'draft' | 'dispatched' | 'partially_received' | 'received' | 'closed_shortage'

export interface AdminWarehouse {
  id: string
  code: string
  name: string
  is_active: boolean
  is_default: boolean
}

export interface AdminWarehousePayload {
  code: string
  name: string
  is_active: boolean
  is_default: boolean
}

export interface AdminBalance {
  id: string
  warehouse: string
  warehouse_code: string
  warehouse_name: string
  product_variant: string
  product_name: string
  sku: string
  sellable_quantity: number
  quarantine_quantity: number
  damaged_quantity: number
  reserved_quantity: number
  available_quantity: number
  physical_quantity: number
  updated_at: string
}

export interface AdminStockMovement {
  id: string
  warehouse: string
  warehouse_code: string
  product_variant: string
  sku: string
  stock_condition: StockCondition
  movement_type: StockMovementType
  quantity_delta: number
  idempotency_key: string
  reason: string
  actor: number | null
  created_at: string
}

export interface AdminTransferLine {
  id: string
  product_variant: string
  sku: string
  product_name: string
  quantity: number
  dispatched_quantity: number
  received_quantity: number
  shortage_quantity: number
  remaining_quantity: number
}

export interface AdminTransferReceiptLine {
  transfer_line: string
  sku: string
  stock_condition: StockCondition
  quantity_received: number
}

export interface AdminTransferReceipt {
  id: string
  idempotency_key: string
  received_by: number | null
  received_at: string
  notes: string
  lines: AdminTransferReceiptLine[]
}

export interface AdminTransfer {
  id: string
  code: string
  source_warehouse: string
  source_warehouse_name: string
  destination_warehouse: string
  destination_warehouse_name: string
  status: TransferStatus
  created_by: number | null
  created_at: string
  updated_at: string
  dispatched_at: string | null
  closed_at: string | null
  closed_by: number | null
  notes: string
  lines: AdminTransferLine[]
  receipts: AdminTransferReceipt[]
}

export function listAllWarehouses() {
  return apiList<AdminWarehouse>(`${INV}/warehouses/`)
}

export function createWarehouse(payload: AdminWarehousePayload) {
  return api<AdminWarehouse>(`${INV}/warehouses/`, { method: 'POST', body: payload, guest: false })
}

export function updateWarehouse(id: string, payload: AdminWarehousePayload) {
  return api<AdminWarehouse>(`${INV}/warehouses/${id}/`, { method: 'PATCH', body: payload, guest: false })
}

export function recordStockMovement(payload: {
  warehouse: string
  product_variant: string
  stock_condition: StockCondition
  movement_type: StockMovementType
  quantity_delta: number
  idempotency_key: string
  reason: string
}) {
  return api<{ movement: AdminStockMovement; created: boolean }>(`${INV}/movements/record/`, {
    method: 'POST',
    body: payload,
    guest: false,
  })
}

export function changeStockCondition(payload: {
  warehouse: string
  product_variant: string
  source_condition: StockCondition
  destination_condition: StockCondition
  quantity: number
  idempotency_key: string
  reason: string
}) {
  return api<{ created: boolean }>(`${INV}/conditions/change/`, { method: 'POST', body: payload, guest: false })
}

export function createTransfer(payload: {
  code: string
  source_warehouse: string
  destination_warehouse: string
  notes: string
}) {
  return api<AdminTransfer>(`${INV}/transfers/`, { method: 'POST', body: payload, guest: false })
}

export function updateTransferNotes(id: string, notes: string) {
  return api<AdminTransfer>(`${INV}/transfers/${id}/`, { method: 'PATCH', body: { notes }, guest: false })
}

export function addTransferLine(transferId: string, payload: { product_variant: string; quantity: number }) {
  return api<AdminTransferLine>(`${INV}/transfers/${transferId}/lines/`, { method: 'POST', body: payload, guest: false })
}

export function updateTransferLine(transferId: string, lineId: string, quantity: number) {
  return api<AdminTransferLine>(`${INV}/transfers/${transferId}/lines/${lineId}/`, {
    method: 'PATCH',
    body: { quantity },
    guest: false,
  })
}

export function removeTransferLine(transferId: string, lineId: string) {
  return api<void>(`${INV}/transfers/${transferId}/lines/${lineId}/`, { method: 'DELETE', guest: false })
}

export function dispatchTransfer(transferId: string) {
  return api<{ transfer: AdminTransfer; created: boolean }>(`${INV}/transfers/${transferId}/dispatch/`, {
    method: 'POST',
    guest: false,
  })
}

export function receiveTransfer(
  transferId: string,
  payload: {
    idempotency_key: string
    notes: string
    lines: { transfer_line_id: string; stock_condition: StockCondition; quantity_received: number }[]
  },
) {
  return api<{ receipt: AdminTransferReceipt; created: boolean }>(`${INV}/transfers/${transferId}/receipts/`, {
    method: 'POST',
    body: payload,
    guest: false,
  })
}

export function closeTransferShortage(transferId: string) {
  return api<{ transfer: AdminTransfer; closed: boolean }>(`${INV}/transfers/${transferId}/close-shortage/`, {
    method: 'POST',
    guest: false,
  })
}
