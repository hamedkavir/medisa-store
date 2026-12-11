import { api, apiList } from '@/shared/lib/api'

const CATALOG = '/admin/catalog'

export interface AdminCategoryRow {
  id: string
  name: string
  slug: string
  description: string
  parent: string | null
  is_active: boolean
  position: number
}

export interface AdminCategoryPayload {
  name: string
  slug: string
  description: string
  parent: string | null
  position: number
  is_active: boolean
}

export interface AdminBrandRow {
  id: string
  name: string
  slug: string
  description: string
  is_active: boolean
}

export interface AdminBrandPayload {
  name: string
  slug: string
  description: string
  is_active: boolean
}

export type AdminCollectionRow = AdminBrandRow
export type AdminCollectionPayload = AdminBrandPayload

export interface AdminCollectionProductRow {
  id: string
  product_id: string
  product_name: string
  product_slug: string
  position: number
  sku_list: string[]
}

export type AdminAttributeDataType = 'text' | 'integer' | 'decimal' | 'boolean' | 'option'
export type AdminAttributeScope = 'product' | 'variant'

export interface AdminAttributeRow {
  id: string
  name: string
  slug: string
  data_type: AdminAttributeDataType
  scope: AdminAttributeScope
  is_filterable: boolean
  is_displayable: boolean
}

export type AdminAttributePayload = Omit<AdminAttributeRow, 'id'>

export interface AdminAttributeOptionRow {
  id: string
  value: string
  position: number
  is_active: boolean
}

export function listAllAdminCategories() {
  return apiList<AdminCategoryRow>(`${CATALOG}/categories/`)
}

export function createAdminCategory(payload: AdminCategoryPayload) {
  return api<AdminCategoryRow>(`${CATALOG}/categories/`, { method: 'POST', body: payload, guest: false })
}

export function updateAdminCategory(id: string, payload: AdminCategoryPayload) {
  return api<AdminCategoryRow>(`${CATALOG}/categories/${id}/`, { method: 'PATCH', body: payload, guest: false })
}

export function deactivateAdminCategory(id: string) {
  return api<AdminCategoryRow>(`${CATALOG}/categories/${id}/deactivate/`, { method: 'POST', guest: false })
}

export function listAllAdminBrands() {
  return apiList<AdminBrandRow>(`${CATALOG}/brands/`)
}

export function createAdminBrand(payload: AdminBrandPayload) {
  return api<unknown>(`${CATALOG}/brands/`, { method: 'POST', body: payload, guest: false })
}

export function updateAdminBrand(id: string, payload: AdminBrandPayload) {
  return api<unknown>(`${CATALOG}/brands/${id}/`, { method: 'PATCH', body: payload, guest: false })
}

export function deactivateAdminBrand(id: string) {
  return api<AdminBrandRow>(`${CATALOG}/brands/${id}/deactivate/`, { method: 'POST', guest: false })
}

export function createAdminCollection(payload: AdminCollectionPayload) {
  return api<AdminCollectionRow>(`${CATALOG}/collections/`, { method: 'POST', body: payload, guest: false })
}

export function updateAdminCollection(id: string, payload: AdminCollectionPayload) {
  return api<AdminCollectionRow>(`${CATALOG}/collections/${id}/`, { method: 'PATCH', body: payload, guest: false })
}

export function deactivateAdminCollection(id: string) {
  return api<AdminCollectionRow>(`${CATALOG}/collections/${id}/deactivate/`, { method: 'POST', guest: false })
}

export function addCollectionProduct(collectionId: string, productId: string, position: number) {
  return api<unknown>(`${CATALOG}/collections/${collectionId}/products/`, {
    method: 'POST',
    body: { product_id: productId, position },
    guest: false,
  })
}

export function updateCollectionProductPosition(collectionId: string, productId: string, position: number) {
  return api<AdminCollectionProductRow>(`${CATALOG}/collections/${collectionId}/products/${productId}/`, {
    method: 'PATCH',
    body: { position },
    guest: false,
  })
}

export function removeCollectionProduct(collectionId: string, productId: string) {
  return api<void>(`${CATALOG}/collections/${collectionId}/products/${productId}/`, { method: 'DELETE', guest: false })
}

export function createAdminAttribute(payload: AdminAttributePayload) {
  return api<AdminAttributeRow>(`${CATALOG}/attributes/`, { method: 'POST', body: payload, guest: false })
}

export function updateAdminAttribute(id: string, payload: AdminAttributePayload) {
  return api<AdminAttributeRow>(`${CATALOG}/attributes/${id}/`, { method: 'PATCH', body: payload, guest: false })
}

export function listAllAttributeOptions(attributeId: string) {
  return apiList<AdminAttributeOptionRow>(`${CATALOG}/attributes/${attributeId}/options/`)
}

export function createAttributeOption(attributeId: string, payload: { value: string; position: number }) {
  return api<AdminAttributeOptionRow>(`${CATALOG}/attributes/${attributeId}/options/`, {
    method: 'POST',
    body: payload,
    guest: false,
  })
}

export function updateAttributeOption(attributeId: string, optionId: string, payload: { value: string; position: number }) {
  return api<AdminAttributeOptionRow>(`${CATALOG}/attributes/${attributeId}/options/${optionId}/`, {
    method: 'PATCH',
    body: payload,
    guest: false,
  })
}

export function deactivateAttributeOption(attributeId: string, optionId: string) {
  return api<AdminAttributeOptionRow>(`${CATALOG}/attributes/${attributeId}/options/${optionId}/deactivate/`, {
    method: 'POST',
    guest: false,
  })
}
