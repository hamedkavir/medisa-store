import { cn } from '@/shared/lib/cn'

type EditorialVariant = 'hero' | 'seasonal'

export interface EditorialArtworkProps {
  label: string
  variant?: EditorialVariant
  className?: string
}

export function EditorialArtwork({
  label,
  variant = 'hero',
  className,
}: EditorialArtworkProps) {
  return (
    <div
      role="img"
      aria-label={label}
      className={cn(
        'relative overflow-hidden border border-outline-variant',
        variant === 'hero'
          ? 'aspect-[4/5] bg-warm-ivory sm:aspect-[16/10] lg:aspect-[16/11]'
          : 'aspect-[16/9] bg-soft-sage-tint',
        className,
      )}
    >
      {variant === 'hero' ? (
        <>
          <div className="absolute inset-y-0 right-0 w-[58%] bg-dusty-pink-tint" />
          <div className="absolute bottom-0 left-0 h-[62%] w-[46%] bg-soft-sage-tint" />
          <div className="absolute right-[12%] top-[12%] h-[46%] w-[34%] border border-primary/25" />
          <div className="absolute bottom-[13%] left-[13%] size-16 bg-soft-sage sm:size-24" />
          <div className="absolute bottom-[22%] right-[18%] h-px w-[34%] bg-primary/30" />
        </>
      ) : (
        <>
          <div className="absolute inset-y-0 left-0 w-[54%] bg-dusty-pink-tint" />
          <div className="absolute right-0 top-0 h-full w-[38%] bg-warm-ivory" />
          <div className="absolute left-[10%] top-[16%] h-[58%] w-[26%] border border-primary/25" />
          <div className="absolute bottom-[12%] right-[12%] size-14 bg-soft-sage sm:size-20" />
          <div className="absolute bottom-[18%] left-[18%] h-px w-[26%] bg-primary/25" />
        </>
      )}

      <div className="absolute inset-0 flex flex-col items-center justify-center gap-gutter-sm px-gutter-lg text-center">
        <span
          dir="ltr"
          className="font-brand text-display-lg-mobile uppercase tracking-widest text-primary lg:text-display-lg"
        >
          MEDISA
        </span>
        <span className="font-label text-label-md tracking-wide text-on-surface-muted">
          استایل تو، امضای تو
        </span>
      </div>

      <span
        dir="ltr"
        className="absolute bottom-gutter-md left-gutter-md font-label text-label-sm uppercase tracking-widest text-on-surface-muted"
      >
        MEDISA / {variant === 'hero' ? 'STYLE NOTES' : 'EDIT 01'}
      </span>
    </div>
  )
}
