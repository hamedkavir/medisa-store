import { useRef } from 'react'
import { ChevronLeft, ChevronRight } from 'lucide-react'
import type { CatalogProduct } from '@/features/catalog/types'
import { ProductCard } from '@/features/catalog/components/ProductCard'

export interface ProductRailProps {
  products: CatalogProduct[]
}

export function ProductRail({ products }: ProductRailProps) {
  const railRef = useRef<HTMLDivElement>(null)

  function scrollRail(direction: 'previous' | 'next') {
    const rail = railRef.current
    if (!rail) return

    const items = Array.from(rail.children) as HTMLElement[]
    if (!items.length) return

    const railBounds = rail.getBoundingClientRect()
    let currentIndex = 0
    let closestDistance = Number.POSITIVE_INFINITY

    items.forEach((item, index) => {
      const distance = Math.abs(item.getBoundingClientRect().right - railBounds.right)
      if (distance < closestDistance) {
        closestDistance = distance
        currentIndex = index
      }
    })
    const offset = direction === 'next' ? 1 : -1
    const targetIndex = Math.max(0, Math.min(items.length - 1, currentIndex + offset))

    items[targetIndex]?.scrollIntoView({
      behavior: 'smooth',
      block: 'nearest',
      inline: 'start',
    })
  }

  return (
    <div>
      <div className="mb-gutter-sm flex items-center justify-end gap-2">
        <button
          type="button"
          aria-label="محصولات قبلی"
          onClick={() => scrollRail('previous')}
          className="inline-flex size-9 items-center justify-center border border-outline-variant text-on-surface transition-colors hover:bg-surface-container"
        >
          <ChevronRight aria-hidden="true" size={18} />
        </button>
        <button
          type="button"
          aria-label="محصولات بعدی"
          onClick={() => scrollRail('next')}
          className="inline-flex size-9 items-center justify-center border border-outline-variant text-on-surface transition-colors hover:bg-surface-container"
        >
          <ChevronLeft aria-hidden="true" size={18} />
        </button>
      </div>

      <div
        ref={railRef}
        dir="rtl"
        className="flex snap-x snap-mandatory gap-gutter-md overflow-x-auto overscroll-x-contain pb-gutter-sm [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
      >
        {products.map((product) => (
          <div
            key={product.id}
            className="w-[72%] min-w-[190px] max-w-[270px] shrink-0 snap-start sm:w-[calc((100%-2rem)/3)] sm:max-w-none lg:w-[calc((100%-3rem)/4)]"
          >
            <ProductCard product={product} />
          </div>
        ))}
      </div>
    </div>
  )
}
