import type { CatalogProduct } from '@/features/catalog/types'
import { ProductCard } from '@/features/catalog/components/ProductCard'

export interface ProductRailProps {
  products: CatalogProduct[]
}

/**
 * Responsive product grid matching the Lovable reference:
 * two columns on mobile and four columns on desktop.
 */
export function ProductRail({ products }: ProductRailProps) {
  return (
    <div className="grid grid-cols-2 items-stretch gap-gutter-sm sm:gap-gutter-md lg:grid-cols-4 lg:gap-gutter-lg">
      {products.map((product) => (
        <div key={product.id} className="min-w-0">
          <ProductCard product={product} />
        </div>
      ))}
    </div>
  )
}
