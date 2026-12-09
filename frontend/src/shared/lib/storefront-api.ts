import { api, clearGuestToken, getGuestToken, ApiError } from './api'
import type { CatalogProduct } from '@/features/catalog/types'

type RawProduct = { id: string; slug: string; title: string; description: string; price_toman: number; is_available: boolean; primary_image: { url: string; alt_text: string } | null; gallery: { id: string; url: string; alt_text: string }[]; categories: { slug: string; name: string }[]; variants: RawVariant[]; specifications: { label: string; value: string }[] }
export type RawVariant = { id: string; sku: string; name: string; price_toman: number; available_quantity: number; media: { id: string; url: string; alt_text: string }[] }
export type ProductDetailData = Omit<CatalogProduct, 'colors' | 'sizes'> & { description: string; variants: RawVariant[]; gallery: { id: string; src: string; alt: string }[]; specifications: { label: string; value: string }[]; category?: { label: string; group?: string } }

export function mapProduct(raw: RawProduct): ProductDetailData {
  const availableQuantity = raw.variants.reduce(
    (total, variant) => total + Math.max(0, variant.available_quantity),
    0,
  )

  return {
    id: raw.id,
    slug: raw.slug,
    title: raw.title,
    price: raw.price_toman,
    isAvailable: raw.is_available || availableQuantity > 0,
    availableQuantity,
    image: raw.primary_image?.url ?? null,
    description: raw.description,
    variants: raw.variants,
    gallery: raw.gallery.map((image) => ({ id: image.id, src: image.url, alt: image.alt_text || raw.title })),
    specifications: raw.specifications,
    category: raw.categories[0] ? { label: raw.categories[0].name, group: raw.categories[0].slug } : undefined,
  }
}

export async function listProducts(params: URLSearchParams = new URLSearchParams()) {
  return (await listProductsPage(params)).products
}

export async function listProductsPage(params: URLSearchParams = new URLSearchParams()) {
  const query = params.toString()
  const response = await api<{ count: number; next: string | null; previous: string | null; results: RawProduct[] }>(`/catalog/products/${query ? `?${query}` : ''}`, { guest: false })
  const page = (url: string | null) => url ? Number(new URL(url, window.location.origin).searchParams.get('page') ?? 1) : null
  return { products: response.results.map(mapProduct), total: response.count, nextPage: page(response.next), previousPage: page(response.previous) }
}

export async function getProduct(slug: string) {
  return mapProduct(await api<RawProduct>(`/catalog/products/${encodeURIComponent(slug)}/`, { guest: false }))
}

export async function getGuestTokenEnsured() {
  if (getGuestToken()) return getGuestToken() as string
  await api('/cart/', { guest: true }).catch((error: unknown) => {
    if (!(error instanceof ApiError) || error.status !== 400) throw error
  })
  return getGuestToken() as string
}

export type CartPayload = { items: { id: string; variant_id: string; product_id: string; product_slug: string; product_name: string; variant_name: string; quantity: number; unit_price_toman: number; line_total_toman: number; available_quantity: number; image: string | null }[]; subtotal_toman: number; discount_toman: number; total_toman: number }

export async function getCart() {
  try { return await api<CartPayload>('/cart/') }
  catch (error) {
    if (!(error instanceof ApiError) || error.status !== 400 || !getGuestToken()) throw error
    clearGuestToken()
    return api<CartPayload>('/cart/')
  }
}
export async function addToCart(variantId: string, quantity: number) { return api<CartPayload>('/cart/', { method: 'POST', body: { variant_id: variantId, quantity } }) }
export async function updateCartItem(id: string, quantity: number) { return api<CartPayload>(`/cart/items/${id}/`, { method: 'PATCH', body: { quantity } }) }
export async function removeCartItem(id: string) { return api<CartPayload>(`/cart/items/${id}/`, { method: 'DELETE' }) }

export async function getWishlist() { return api<{ items: { id: string; product: RawProduct }[] }>('/wishlist/') }
export async function addWishlistProduct(productId: string) { return api<{ id: string }>('/wishlist/', { method: 'POST', body: { product_id: productId } }) }
export async function removeWishlistItem(id: string) { return api<void>(`/wishlist/items/${id}/`, { method: 'DELETE' }) }
