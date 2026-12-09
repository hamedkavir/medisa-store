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
  const canPurchase = inStock && Boolean(selectedVariant) && maxQuantity > 0

  function handleAddToCart() {
    if (!onAddToCart || !canPurchase || !selectedVariant) return

    onAddToCart({
      variantId: selectedVariant.id,
      color: selectedVariant.name || undefined,
      quantity: safeQuantity,
    })
  }

  const addToCartHandler = onAddToCart ? handleAddToCart : undefined

  return (
    <>
      <div className="mx-auto mt-gutter-md grid max-w-[69rem] gap-gutter-lg md:grid-cols-[minmax(18rem,0.9fr)_minmax(0,1.1fr)] md:items-start lg:mt-gutter-sm lg:grid-cols-[minmax(21rem,0.9fr)_minmax(0,1.15fr)] lg:gap-gutter-xl">
        <div className="order-2 min-w-0 md:order-1">
          <div>
            <ProductBreadcrumb category={product.category} productTitle={product.title} />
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
              onWishlist={onWishlist}
            />
          </div>
        </div>

        <div className="order-1 min-w-0 md:order-2 md:pt-gutter-md lg:pt-gutter-lg">
          <ProductGallery images={galleryImages} title={product.title} />
        </div>
      </div>

      <ProductSpecifications
        description={product.description}
        specifications={product.specifications}
        shippingNote={product.shippingNote}
      />

      {inStock ? (
        <MobilePurchaseBar
          product={displayProduct}
          canPurchase={canPurchase}
          onAddToCart={addToCartHandler}
        />
      ) : null}
    </>
  )
}
