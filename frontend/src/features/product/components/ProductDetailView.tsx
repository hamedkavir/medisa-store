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
}

export function ProductDetailView({
  product,
  onAddToCart,
}: ProductDetailViewProps) {
  const availableColors =
    product.colors?.filter((color) => color.available !== false) ?? []
  const availableSizes =
    product.sizes?.filter((size) => size.available !== false) ?? []

  const [selectedColor, setSelectedColor] = useState(
    availableColors[0]?.name ?? '',
  )
  const [selectedSize, setSelectedSize] = useState(
    availableSizes[0]?.label ?? '',
  )
  const [quantity, setQuantity] = useState(1)

  const galleryImages =
    product.gallery && product.gallery.length > 0
      ? product.gallery
      : product.image
        ? [{ id: product.id, src: product.image, alt: product.title }]
        : []

  const inStock =
    product.isAvailable === true &&
    (product.stockQuantity === undefined || product.stockQuantity > 0)
  const maxQuantity =
    product.stockQuantity !== undefined && product.stockQuantity > 0
      ? product.stockQuantity
      : inStock
        ? 1
        : 0
  const safeQuantity = Math.min(quantity, Math.max(1, maxQuantity))
  const hasColors = Boolean(product.colors?.length)
  const hasSizes = Boolean(product.sizes?.length)
  const optionsSelected =
    (!hasColors || Boolean(selectedColor)) &&
    (!hasSizes || Boolean(selectedSize))
  const canPurchase = inStock && optionsSelected && maxQuantity > 0

  function handleAddToCart() {
    if (!onAddToCart || !canPurchase) return

    onAddToCart({
      color: selectedColor || undefined,
      size: selectedSize || undefined,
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
            product={product}
            selectedColor={selectedColor}
            selectedSize={selectedSize}
            quantity={safeQuantity}
            maxQuantity={Math.max(1, maxQuantity)}
            inStock={inStock}
            canPurchase={canPurchase}
            onColorChange={setSelectedColor}
            onSizeChange={setSelectedSize}
            onQuantityChange={setQuantity}
            onAddToCart={addToCartHandler}
          />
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
            product={product}
            canPurchase={canPurchase}
            onAddToCart={addToCartHandler}
          />
        </>
      ) : null}
    </>
  )
}
