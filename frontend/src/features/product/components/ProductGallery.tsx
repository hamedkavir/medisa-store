import { useState } from 'react'
import type { TouchEvent } from 'react'
import { ImageOff, Maximize2 } from 'lucide-react'
import { cn } from '@/shared/lib/cn'
import { Icon } from '@/shared/ui/Icon'
import { Modal } from '@/shared/ui/Modal'
import { ResilientImage } from '@/shared/ui/ResilientImage'
import type { ProductGalleryImage } from '../types'

export interface ProductGalleryProps {
  images: ProductGalleryImage[]
  title: string
}

export function ProductGallery({ images, title }: ProductGalleryProps) {
  const [activeIndex, setActiveIndex] = useState(0)
  const [touchStart, setTouchStart] = useState<number | null>(null)
  const [lightboxOpen, setLightboxOpen] = useState(false)

  if (images.length === 0) {
    return (
      <div className="mx-auto flex aspect-[4/5] w-full max-w-[474px] flex-col items-center justify-center gap-gutter-sm bg-surface-container p-gutter-lg text-center">
        <Icon icon={ImageOff} size="lg" className="text-on-surface-muted" />
        <p className="font-body text-body-sm text-on-surface-muted">
          تصویری برای این محصول ثبت نشده است.
        </p>
      </div>
    )
  }

  const safeIndex = Math.min(activeIndex, images.length - 1)
  const activeImage = images[safeIndex]

  function showPrevious() {
    setActiveIndex((current) => (current - 1 + images.length) % images.length)
  }

  function showNext() {
    setActiveIndex((current) => (current + 1) % images.length)
  }

  function handleTouchEnd(event: TouchEvent<HTMLDivElement>) {
    if (touchStart === null || images.length < 2) return
    const endX = event.changedTouches[0]?.clientX
    if (endX === undefined) {
      setTouchStart(null)
      return
    }
    const delta = endX - touchStart
    if (Math.abs(delta) > 45) {
      if (delta > 0) showPrevious()
      else showNext()
    }
    setTouchStart(null)
  }

  return (
    <div className="flex min-w-0 flex-col-reverse gap-gutter-md lg:flex-row-reverse lg:items-start lg:justify-start lg:gap-gutter-md">
      {images.length > 1 ? (
        <div className="no-scrollbar flex gap-gutter-sm overflow-x-auto pb-1 lg:w-[76px] lg:shrink-0 lg:flex-col lg:overflow-y-auto lg:overflow-x-hidden lg:pb-0">
          {images.map((image, index) => {
            const selected = index === safeIndex

            return (
              <button
                key={image.id ?? `${image.src ?? 'missing'}-${index}`}
                type="button"
                aria-label={`نمایش تصویر ${index + 1} از ${images.length}`}
                aria-pressed={selected}
                onClick={() => setActiveIndex(index)}
                className={cn(
                  'aspect-[4/5] w-[62px] shrink-0 overflow-hidden border bg-surface-container transition duration-200 lg:w-full',
                  selected
                    ? 'border-primary opacity-100'
                    : 'border-transparent opacity-55 hover:border-outline hover:opacity-100',
                )}
              >
                <ResilientImage src={image.src} alt={image.alt} fit="cover" />
              </button>
            )
          })}
        </div>
      ) : null}

      <div className="relative min-w-0 flex-1">
        <div
          className="media-frame relative mx-auto aspect-[4/5] w-full max-w-[474px] bg-surface-container lg:mx-0 lg:me-auto"
          onTouchStart={(event) => setTouchStart(event.touches[0]?.clientX ?? null)}
          onTouchEnd={handleTouchEnd}
        >
          <ResilientImage
            src={activeImage?.src}
            alt={activeImage?.alt ?? title}
            fit="contain"
          />
          <button
            type="button"
            onClick={() => setLightboxOpen(true)}
            className="absolute bottom-4 end-4 inline-flex items-center gap-1.5 bg-surface/90 px-3 py-2 font-label text-[10px] tracking-[0.08em] text-on-surface backdrop-blur-sm transition-colors hover:bg-surface"
          >
            <Maximize2 aria-hidden="true" size={13} />
            بزرگ‌نمایی
          </button>
        </div>
        {images.length > 1 ? (
          <>
            <span className="absolute bottom-3 start-3 bg-surface/90 px-2.5 py-1 font-label text-label-sm text-on-surface backdrop-blur">
              {safeIndex + 1} / {images.length}
            </span>
            <div className="mt-3 flex justify-center gap-1.5 lg:hidden" aria-label="موقعیت تصویر">
              {images.map((image, index) => (
                <button
                  key={image.id ?? `dot-${index}`}
                  type="button"
                  aria-label={`تصویر ${index + 1}`}
                  aria-pressed={index === safeIndex}
                  onClick={() => setActiveIndex(index)}
                  className={cn(
                    'h-1 rounded-full transition-all',
                    index === safeIndex ? 'w-6 bg-primary' : 'w-1 bg-outline-variant',
                  )}
                />
              ))}
            </div>
          </>
        ) : null}
      </div>

      <Modal
        open={lightboxOpen}
        onClose={() => setLightboxOpen(false)}
        title={title}
        description="نمایش بزرگ تصویر محصول"
        size="lg"
      >
        <div className="relative h-[70svh] w-full bg-surface-container">
          <ResilientImage src={activeImage?.src} alt={activeImage?.alt ?? title} fit="contain" />
        </div>
      </Modal>
    </div>
  )
}
