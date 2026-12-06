import { useId } from 'react'
import { Truck } from 'lucide-react'
import { Icon } from '@/shared/ui/Icon'
import type { ProductSpecification } from '../types'

export interface ProductSpecificationsProps {
  specifications?: ProductSpecification[]
  shippingNote?: string
}

export function ProductSpecifications({
  specifications = [],
  shippingNote,
}: ProductSpecificationsProps) {
  const titleId = useId()

  if (specifications.length === 0 && !shippingNote) return null

  return (
    <section
      aria-labelledby={titleId}
      className="mt-section border-t border-outline-variant pt-section"
    >
      <h2
        id={titleId}
        className="font-headline text-headline-md text-on-surface"
      >
        مشخصات محصول
      </h2>

      {specifications.length > 0 ? (
        <dl className="mt-gutter-md grid gap-x-gutter-lg gap-y-gutter-sm border border-outline-variant bg-surface-container p-gutter-md sm:grid-cols-2">
          {specifications.map((specification, index) => (
            <div
              key={`${specification.label}-${index}`}
              className="flex items-baseline justify-between gap-gutter-sm border-b border-outline-variant pb-gutter-xs sm:border-b-0 sm:pb-0"
            >
              <dt className="font-body text-body-sm text-on-surface-muted">
                {specification.label}
              </dt>
              <dd className="font-body text-body-sm text-on-surface">
                {specification.value}
              </dd>
            </div>
          ))}
        </dl>
      ) : null}

      {shippingNote ? (
        <div className="mt-gutter-md flex items-start gap-gutter-sm border border-outline-variant bg-surface-white p-gutter-md font-body text-body-sm text-on-surface-muted">
          <Icon icon={Truck} size="md" className="mt-0.5 shrink-0 text-on-surface" />
          <span>{shippingNote}</span>
        </div>
      ) : null}
    </section>
  )
}
