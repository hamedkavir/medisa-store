import { useState } from 'react'
import type { ImgHTMLAttributes } from 'react'
import { cn } from '@/shared/lib/cn'

export interface ResilientImageProps
  extends Omit<ImgHTMLAttributes<HTMLImageElement>, 'src' | 'alt'> {
  src?: string | null
  alt: string
  fit?: 'cover' | 'contain'
  containerClassName?: string
  fallbackLabel?: string
}

export function ResilientImage({
  src,
  alt,
  fit = 'cover',
  className,
  containerClassName,
  fallbackLabel = 'MEDISA',
  loading = 'lazy',
  decoding = 'async',
  onError,
  ...props
}: ResilientImageProps) {
  const [failedSrc, setFailedSrc] = useState<string | null>(null)
  const failed = Boolean(src) && failedSrc === src

  if (!src || failed) {
    return (
      <div
        role="img"
        aria-label={alt}
        className={cn(
          'flex h-full w-full flex-col items-center justify-center gap-gutter-xs border border-outline-variant bg-surface-container p-gutter-md text-center',
          containerClassName,
        )}
      >
        <span
          dir="ltr"
          className="font-brand text-brand-wordmark-mobile uppercase tracking-widest text-on-surface-muted"
        >
          {fallbackLabel}
        </span>
        <span className="line-clamp-2 font-body text-body-sm text-on-surface-muted">
          {alt}
        </span>
      </div>
    )
  }

  return (
    <img
      src={src}
      alt={alt}
      loading={loading}
      decoding={decoding}
      onError={(event) => {
        setFailedSrc(src)
        onError?.(event)
      }}
      className={cn(
        'block h-full w-full',
        fit === 'cover' ? 'object-cover' : 'object-contain',
        className,
      )}
      {...props}
    />
  )
}
