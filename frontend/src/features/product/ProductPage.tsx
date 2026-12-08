import { ProductBreadcrumb } from './components/ProductBreadcrumb'
import { ProductDetailSkeleton } from './components/ProductDetailSkeleton'
import { ProductDetailView } from './components/ProductDetailView'
import { ProductErrorState } from './components/ProductErrorState'
import { ProductUnavailableState } from './components/ProductUnavailableState'
import type { ProductDetailLoadState } from './types'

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
  const { slug = '' } = useParams()
  const [result, setResult] = useState<{ slug: string; state: ProductDetailLoadState }>({ slug: '', state: { status: 'loading' } })
  const { notify } = useToast()
  useEffect(() => {
    let active = true
    getProduct(slug).then((product) => { if (active) setResult({ slug, state: { status: 'success', product } }) }).catch((error: unknown) => {
      if (active) setResult({ slug, state: error instanceof ApiError && error.status === 404 ? { status: 'unavailable' } : { status: 'error' } })
    })
    return () => { active = false }
  }, [slug])
  async function onAddToCart(selection: { variantId: string; quantity: number }) {
    try { const cart = await addToCart(selection.variantId, selection.quantity); notifyCartUpdated(cart); notify({ tone: 'success', title: 'به سبد اضافه شد', message: 'محصول به سبد خرید اضافه شد.' }) }
    catch (error) { notify({ tone: 'error', title: 'افزودن انجام نشد', message: error instanceof ApiError ? error.message : 'موجودی یا وضعیت محصول تغییر کرده است.' }) }
  }
  const state = result.slug === slug ? result.state : { status: 'loading' as const }
  async function onWishlist() {
    if (state.status !== 'success') return
    try { await addWishlistProduct(state.product.id); notify({ tone: 'success', title: 'ذخیره شد', message: 'محصول به علاقه‌مندی‌ها اضافه شد.' }) }
    catch (error) { notify({ tone: 'error', title: 'ذخیره انجام نشد', message: error instanceof ApiError ? error.message : 'درخواست دوباره انجام شود.' }) }
  }
  return (
    <section className="mx-auto w-full max-w-7xl px-page-margin-mobile py-section lg:px-page-margin">
      {state.status === 'success' ? <ProductDetailView key={state.product.id} product={state.product} onAddToCart={onAddToCart} onWishlist={() => void onWishlist()} /> : <ProductStateContent state={state} />}
    </section>
  )
}
import { useEffect, useState } from 'react'
import { useParams } from 'react-router'
import { addToCart, addWishlistProduct, getProduct } from '@/shared/lib/storefront-api'
import { ApiError } from '@/shared/lib/api'
import { useToast } from '@/shared/ui/Toast'
import { notifyCartUpdated } from '@/features/cart/cart-count-context'
