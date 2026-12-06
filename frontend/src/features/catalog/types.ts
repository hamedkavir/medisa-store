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
  badge?: string
  colors?: CatalogProductColor[]
  sizes?: string[]
  isAvailable?: boolean
}

export interface CatalogFilterState {
  minPrice: string
  maxPrice: string
  sizes: string[]
  colors: string[]
}

export type CatalogLoadState =
  | { status: 'loading' }
  | { status: 'error' }
  | { status: 'success'; products: CatalogProduct[] }
