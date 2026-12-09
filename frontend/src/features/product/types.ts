import type { CatalogProduct, CatalogProductColor } from '@/features/catalog/types'

export interface ProductCategory {
  label: string
  group?: string
}

export interface ProductGalleryImage {
  id?: string
  src: string | null
  alt: string
}

export interface ProductColorOption extends CatalogProductColor {
  available?: boolean
}

export interface ProductSizeOption {
  label: string
  available?: boolean
}

export interface ProductSpecification {
  label: string
  value: string
}

export interface ProductDetail
  extends Omit<CatalogProduct, 'colors' | 'sizes'> {
  description?: string
  category?: ProductCategory
  gallery?: ProductGalleryImage[]
  colors?: ProductColorOption[]
  sizes?: ProductSizeOption[]
  sku?: string
  variantName?: string
  stockQuantity?: number
  specifications?: ProductSpecification[]
  shippingNote?: string
  variants: Array<{ id: string; sku: string; name: string; price_toman: number; available_quantity: number; media: { id: string; url: string; alt_text: string }[] }>
}

export interface ProductSelection {
  variantId: string
  color?: string
  size?: string
  quantity: number
}

export type ProductDetailLoadState =
  | { status: 'loading' }
  | { status: 'error' }
  | { status: 'unavailable' }
  | { status: 'success'; product: ProductDetail }
