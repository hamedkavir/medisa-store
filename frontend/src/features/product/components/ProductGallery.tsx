import { useState } from 'react'
import { ImageOff } from 'lucide-react'
import { cn } from '@/shared/lib/cn'
import { Icon } from '@/shared/ui/Icon'
import { ResilientImage } from '@/shared/ui/ResilientImage'
import type { ProductGalleryImage } from '../types'

export interface ProductGalleryProps {
  images: ProductGalleryImage[]
  title: string
}

export function ProductGallery({ images, title }: ProductGalleryProps) {
  const [activeIndex, setActiveIndex] = useState(0)

  if (images.length === 0) {
    return (
      <div className="flex aspect-[3/4] w-full flex-col items-center justify-center gap-gutter-sm border border-outline-variant bg-surface-container p-gutter-lg text-center">
        <Icon icon={ImageOff} size="lg" className="text-on-surface-muted" />
        <p className="font-body text-body-sm text-on-surface-muted">
          تصویری برای این محصول ثبت نشده است.
        </p>
      </div>
    )
  }

  const safeIndex = Math.min(activeIndex, images.length - 1)
  const activeImage = images[safeIndex]

  return (
    <div className="flex flex-col-reverse gap-gutter-sm lg:flex-row lg:items-start lg:gap-gutter-md">
      {images.length > 1 ? (
        <div className="no-scrollbar flex gap-gutter-sm overflow-x-auto pb-gutter-xs lg:w-20 lg:flex-col lg:overflow-visible lg:pb-0">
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
                  'aspect-[3/4] w-16 shrink-0 overflow-hidden rounded-sm border bg-surface-white transition-colors duration-state-change lg:w-full',
                  selected
                    ? 'border-primary'
                    : 'border-outline-variant hover:border-primary',
                )}
              >
                <ResilientImage src={image.src} alt={image.alt} fit="cover" />
              </button>
            )
          })}
        </div>
      ) : null}

      <div className="min-w-0 flex-1 overflow-hidden rounded-sm border border-outline-variant bg-surface-white">
        <div className="aspect-[3/4]">
          <ResilientImage
            src={activeImage?.src}
            alt={activeImage?.alt ?? title}
            fit="cover"
          />
        </div>
      </div>
    </div>
  )
}
