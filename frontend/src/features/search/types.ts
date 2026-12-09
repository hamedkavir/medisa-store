import type { CatalogProduct } from '@/features/catalog/types'

export type SearchLoadState =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'error' }
  | { status: 'success'; products: CatalogProduct[]; total?: number; nextPage?: number | null; previousPage?: number | null }
