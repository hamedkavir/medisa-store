import { ProductBreadcrumb } from './components/ProductBreadcrumb'
import { ProductDetailSkeleton } from './components/ProductDetailSkeleton'
import { ProductDetailView } from './components/ProductDetailView'
import { ProductErrorState } from './components/ProductErrorState'
import { ProductUnavailableState } from './components/ProductUnavailableState'
import type { ProductDetailLoadState } from './types'

const productState: ProductDetailLoadState = { status: 'unavailable' }

function ProductStateContent({ state }: { state: ProductDetailLoadState }) {
  if (state.status === 'success') {
    return <ProductDetailView key={state.product.id} product={state.product} />
  }

  return (
    <>
      <ProductBreadcrumb />
      {state.status === 'loading' ? <ProductDetailSkeleton /> : null}
      {state.status === 'error' ? <ProductErrorState /> : null}
      {state.status === 'unavailable' ? <ProductUnavailableState /> : null}
    </>
  )
}

export function ProductPage() {
  return (
    <section className="mx-auto w-full max-w-7xl px-page-margin-mobile py-section lg:px-page-margin">
      <ProductStateContent state={productState} />
    </section>
  )
}
