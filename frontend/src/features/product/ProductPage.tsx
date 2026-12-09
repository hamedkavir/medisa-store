import { useEffect, useState } from 'react'
import { ArrowUpLeft } from 'lucide-react'
import { Link, useParams } from 'react-router'
import { ApiError } from '@/shared/lib/api'
import { addToCart, addWishlistProduct, getProduct, listProductsPage } from '@/shared/lib/storefront-api'
import { ProductCard, ProductCardSkeleton } from '@/features/catalog/components/ProductCard'
import type { CatalogProduct } from '@/features/catalog/types'
import { useToast } from '@/shared/ui/Toast'
import { notifyCartUpdated } from '@/features/cart/cart-count-context'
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
  const [result, setResult] = useState<{ slug: string; state: ProductDetailLoadState }>({
    slug: '',
    state: { status: 'loading' },
  })
  const [related, setRelated] = useState<{ key: string; items: CatalogProduct[] }>({
    key: '',
    items: [],
  })
  const { notify } = useToast()

  useEffect(() => {
    let active = true
    getProduct(slug)
      .then((product) => {
        if (active) setResult({ slug, state: { status: 'success', product } })
      })
      .catch((error: unknown) => {
        if (active) {
          setResult({
            slug,
            state:
              error instanceof ApiError && error.status === 404
                ? { status: 'unavailable' }
                : { status: 'error' },
          })
        }
      })
    return () => {
      active = false
    }
  }, [slug])

  const state = result.slug === slug ? result.state : { status: 'loading' as const }
  const relatedProduct = state.status === 'success' ? state.product : null
  const relatedGroup = relatedProduct?.category?.group
  const relatedKey = relatedProduct && relatedGroup ? `${relatedProduct.id}:${relatedGroup}` : ''

  useEffect(() => {
    if (!relatedProduct || !relatedGroup) return
    let active = true
    const params = new URLSearchParams({ category: relatedGroup, sort: 'newest' })
    listProductsPage(params)
      .then((page) => {
        if (!active) return
        const unique = Array.from(
          new Map(
            page.products
              .filter((product) => product.id !== relatedProduct.id && product.slug !== relatedProduct.slug)
              .map((product) => [product.id, product]),
          ).values(),
        ).slice(0, 4)
        setRelated({ key: relatedKey, items: unique })
      })
      .catch(() => {
        if (active) setRelated({ key: relatedKey, items: [] })
      })
    return () => {
      active = false
    }
  }, [relatedGroup, relatedKey, relatedProduct])

  async function onAddToCart(selection: { variantId: string; quantity: number }) {
    try {
      const cart = await addToCart(selection.variantId, selection.quantity)
      notifyCartUpdated(cart)
      notify({ tone: 'success', title: 'به سبد اضافه شد', message: 'محصول به سبد خرید اضافه شد.' })
    } catch (error) {
      notify({
        tone: 'error',
        title: 'افزودن انجام نشد',
        message: error instanceof ApiError ? error.message : 'موجودی یا وضعیت محصول تغییر کرده است.',
      })
    }
  }

  async function onWishlist() {
    if (state.status !== 'success') return
    try {
      await addWishlistProduct(state.product.id)
      notify({ tone: 'success', title: 'ذخیره شد', message: 'محصول به علاقه‌مندی‌ها اضافه شد.' })
    } catch (error) {
      notify({
        tone: 'error',
        title: 'ذخیره انجام نشد',
        message: error instanceof ApiError ? error.message : 'درخواست دوباره انجام شود.',
      })
    }
  }

  const relatedItems = related.key === relatedKey ? related.items : []
  const relatedLoading = Boolean(relatedKey) && related.key !== relatedKey

  return (
    <section className="container-editorial py-gutter-md lg:py-gutter-lg">
      {state.status === 'success' ? (
        <ProductDetailView
          key={state.product.id}
          product={state.product}
          onAddToCart={onAddToCart}
          onWishlist={() => void onWishlist()}
        />
      ) : (
        <ProductStateContent state={state} />
      )}

      {relatedLoading ? (
        <section className="mt-section-lg border-t border-outline-variant pt-section-lg">
          <span className="eyebrow">MORE FROM MEDISA</span>
          <div className="mt-gutter-lg grid grid-cols-2 gap-gutter-sm sm:grid-cols-4 sm:gap-gutter-md">
            {Array.from({ length: 4 }, (_, index) => <ProductCardSkeleton key={index} />)}
          </div>
        </section>
      ) : null}

      {relatedItems.length > 0 ? (
        <section className="mt-section-lg border-t border-outline-variant pt-section-lg">
          <div className="mb-gutter-lg flex items-end justify-between gap-gutter-md">
            <div className="flex flex-col gap-gutter-sm">
              <span className="eyebrow">MORE FROM MEDISA</span>
              <h2 className="editorial-title text-headline-lg-mobile text-on-surface lg:text-headline-lg">
                شاید این‌ها را هم دوست داشته باشی
              </h2>
            </div>
            <Link to={state.status === 'success' && state.product.category?.group ? `/catalog?group=${encodeURIComponent(state.product.category.group)}` : '/catalog'} className="link-editorial shrink-0 text-on-surface">
              مشاهده همه
              <ArrowUpLeft aria-hidden="true" size={15} />
            </Link>
          </div>
          <div className="grid grid-cols-2 gap-gutter-sm sm:grid-cols-4 sm:gap-gutter-md lg:gap-gutter-lg">
            {relatedItems.map((product) => <ProductCard key={product.id} product={product} />)}
          </div>
        </section>
      ) : null}
    </section>
  )
}
