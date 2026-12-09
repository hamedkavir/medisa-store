export interface CatalogProductColor {
  name: string
  swatch: string
}

export interface CatalogProduct {
  id: string
  slug: string
  title: string
  price: number
  compareAtPrice?: number
  image?: string | null
  gallery?: Array<{ id?: string; src: string | null; alt: string }>
  badge?: string
  colors?: CatalogProductColor[]
  sizes?: string[]
  isAvailable?: boolean
  variantId?: string
  availableQuantity?: number
  unitPriceToman?: number
  lineTotalToman?: number
}

export interface CatalogFilterState {
  minPrice: string
  maxPrice: string
  attributes: Record<string, string[]>
}

export type CatalogLoadState =
  | { status: 'loading' }
  | { status: 'error' }
  | { status: 'success'; products: CatalogProduct[]; total?: number; nextPage?: number | null; previousPage?: number | null }
