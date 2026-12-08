import { useState } from 'react'
import type { ProductDetail, ProductSelection } from '../types'
import { MobilePurchaseBar } from './MobilePurchaseBar'
import { ProductBreadcrumb } from './ProductBreadcrumb'
import { ProductGallery } from './ProductGallery'
import { ProductPurchasePanel } from './ProductPurchasePanel'
import { ProductSpecifications } from './ProductSpecifications'

export interface ProductDetailViewProps {
  product: ProductDetail
  onAddToCart?: (selection: ProductSelection) => void
  onWishlist?: () => void
}

export function ProductDetailView({
  product,
  onAddToCart,
  onWishlist,
}: ProductDetailViewProps) {
  const [selectedColor, setSelectedColor] = useState(product.variants.find((variant) => variant.available_quantity > 0)?.id ?? product.variants[0]?.id ?? '')
  const [quantity, setQuantity] = useState(1)

  const selectedVariant = product.variants.find((variant) => variant.id === selectedColor)
    ?? product.variants[0]
  const variantImages = selectedVariant?.media.map((image) => ({ id: image.id, src: image.url, alt: image.alt_text || product.title })) ?? []
  const productImages = product.gallery && product.gallery.length > 0
    ? product.gallery
    : product.image ? [{ id: product.id, src: product.image, alt: product.title }] : []
  const galleryImages = [...productImages, ...variantImages.filter((image) => !productImages.some((base) => base.id === image.id))]
  const displayProduct = selectedVariant
  ? {
      ...product,
      price: selectedVariant.price_toman,
      sku: selectedVariant.sku,
      variantName: selectedVariant.name,
      isAvailable: selectedVariant.available_quantity > 0,
      stockQuantity: selectedVariant.available_quantity,
    }
  : product
  const inStock = Boolean(selectedVariant && selectedVariant.available_quantity > 0)
  const maxQuantity = selectedVariant?.available_quantity ?? 0
  const safeQuantity = Math.min(quantity, Math.max(1, maxQuantity))
  const optionsSelected = Boolean(selectedVariant)
  const canPurchase = inStock && optionsSelected && maxQuantity > 0

  function handleAddToCart() {
    if (!onAddToCart || !canPurchase) return

    onAddToCart({
      variantId: selectedVariant!.id,
      color: selectedVariant?.name || undefined,
      quantity: safeQuantity,
    })
  }

  const addToCartHandler = onAddToCart ? handleAddToCart : undefined

  return (
    <>
      <ProductBreadcrumb category={product.category} productTitle={product.title} />

      <div className="mt-gutter-lg grid gap-gutter-xl lg:grid-cols-12 lg:items-start">
        <div className="lg:col-span-7">
          <ProductGallery images={galleryImages} title={product.title} />
        </div>

        <div className="lg:col-span-5">
          <ProductPurchasePanel
            product={displayProduct}
            selectedColor={selectedVariant?.id ?? ''}
            quantity={safeQuantity}
            maxQuantity={Math.max(1, maxQuantity)}
            inStock={inStock}
            canPurchase={canPurchase}
            onColorChange={setSelectedColor}
            onQuantityChange={setQuantity}
            onAddToCart={addToCartHandler}
          />
          <button type="button" onClick={onWishlist} className="mt-gutter-sm w-full rounded-sm border border-outline-variant bg-surface-white py-gutter-sm font-label text-label-md text-on-surface hover:border-primary">افزودن به علاقه‌مندی‌ها</button>
        </div>
      </div>

      <ProductSpecifications
        specifications={product.specifications}
        shippingNote={product.shippingNote}
      />

      {inStock ? (
        <>
          <div className="h-20 lg:hidden" aria-hidden="true" />
          <MobilePurchaseBar
            product={displayProduct}
            canPurchase={canPurchase}
            onAddToCart={addToCartHandler}
          />
        </>
      ) : null}
    </>
  )
}
