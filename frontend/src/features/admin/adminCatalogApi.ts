import { api, apiForm, apiList } from '@/shared/lib/api'

export interface AdminCategory {
  id: string
  name: string
  slug: string
  is_active: boolean
}

export interface AdminBrand {
  id: string
  name: string
  slug: string
  is_active: boolean
}

export interface AdminVariant {
  id: string
  product_id: string
  product_name: string
  sku: string
  name: string
  price_override_toman: number | null
  effective_price_toman: number
  is_active: boolean
}

export interface AdminProduct {
  id: string
  name: string
  slug: string
  description: string
  brand: { id: string; name: string; slug: string } | null
  base_price_toman: number
  is_active: boolean
  is_published: boolean
  categories: { id: string; name: string; slug: string }[]
  variants: AdminVariant[]
}

export interface AdminProductMedia {
  id: string
  image_url: string
  alt_text: string
  position: number
  is_primary: boolean
}

export async function listAdminProducts() {
  return apiList<AdminProduct>('/admin/catalog/products/')
}

export async function listAdminCategories() {
  return apiList<AdminCategory>('/admin/catalog/categories/?is_active=true')
}

export async function listAdminBrands() {
  return apiList<AdminBrand>('/admin/catalog/brands/?is_active=true')
}

export function createAdminProduct(payload: {
  name: string
  slug: string
  description: string
  brand: string | null
  base_price_toman: number
  is_active: boolean
  is_published: boolean
  categories: string[]
  first_variant: { sku: string; name: string; price_override_toman: number | null }
}) {
  return api<AdminProduct>('/admin/catalog/products/', { method: 'POST', body: payload, guest: false })
}

export function updateAdminProduct(id: string, payload: Partial<{
  name: string
  slug: string
  description: string
  brand: string | null
  base_price_toman: number
  is_active: boolean
  is_published: boolean
  categories: string[]
}>) {
  return api<AdminProduct>(`/admin/catalog/products/${id}/`, { method: 'PATCH', body: payload, guest: false })
}

export function deactivateAdminProduct(id: string) {
  return api<AdminProduct>(`/admin/catalog/products/${id}/deactivate/`, { method: 'POST', guest: false })
}

export function createAdminVariant(productId: string, payload: {
  sku: string
  name: string
  price_override_toman: number | null
}) {
  return api<AdminVariant>(`/admin/catalog/products/${productId}/variants/`, {
    method: 'POST', body: payload, guest: false,
  })
}

export function updateAdminVariant(id: string, payload: { name: string; price_override_toman: number | null }) {
  return api<AdminVariant>(`/admin/catalog/variants/${id}/`, { method: 'PATCH', body: payload, guest: false })
}

export function deactivateAdminVariant(id: string) {
  return api<AdminVariant>(`/admin/catalog/variants/${id}/deactivate/`, { method: 'POST', guest: false })
}

export function listProductMedia(productId: string) {
  return apiList<AdminProductMedia>(`/admin/catalog/products/${productId}/media/`)
}

export function uploadProductMedia(productId: string, file: File, altText: string, position: number) {
  const form = new FormData()
  form.append('image', file)
  form.append('alt_text', altText)
  form.append('position', String(position))
  return apiForm<AdminProductMedia>(`/admin/catalog/products/${productId}/media/`, form)
}

export function setPrimaryProductMedia(productId: string, mediaId: string) {
  return api<AdminProductMedia>(`/admin/catalog/products/${productId}/media/${mediaId}/set-primary/`, {
    method: 'POST', guest: false,
  })
}

export function listVariantMedia(variantId: string) {
  return apiList<AdminProductMedia>(`/admin/catalog/variants/${variantId}/media/`)
}

export function uploadVariantMedia(variantId: string, file: File, altText: string, position: number) {
  const form = new FormData()
  form.append('image', file)
  form.append('alt_text', altText)
  form.append('position', String(position))
  return apiForm<AdminProductMedia>(`/admin/catalog/variants/${variantId}/media/`, form)
}

export function setPrimaryVariantMedia(variantId: string, mediaId: string) {
  return api<AdminProductMedia>(`/admin/catalog/variants/${variantId}/media/${mediaId}/set-primary/`, {
    method: 'POST', guest: false,
  })
}
