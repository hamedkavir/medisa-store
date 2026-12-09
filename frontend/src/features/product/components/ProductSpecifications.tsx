import { useId, useState } from 'react'
import { Truck } from 'lucide-react'
import { Icon } from '@/shared/ui/Icon'
import type { ProductSpecification } from '../types'

export interface ProductSpecificationsProps {
  description?: string
  specifications?: ProductSpecification[]
  shippingNote?: string
}

export function ProductSpecifications({
  description,
  specifications = [],
  shippingNote,
}: ProductSpecificationsProps) {
  const titleId = useId()
  const descriptionTabId = useId()
  const specificationsTabId = useId()
  const [activeTab, setActiveTab] = useState<'description' | 'specifications'>('description')
  const hasDescription = Boolean(description?.trim())
  const hasSpecifications = specifications.length > 0

  if (!hasDescription && !hasSpecifications && !shippingNote) return null

  const selectedTab = activeTab === 'description' && !hasDescription ? 'specifications' : activeTab

  return (
    <section
      aria-label="اطلاعات محصول"
      className="mx-auto mt-gutter-xl max-w-[69rem] rounded-md border border-outline-variant bg-surface-white"
    >
      {hasDescription || hasSpecifications ? (
        <div>
          {hasDescription && hasSpecifications ? (
            <div id={titleId} role="tablist" aria-label="بخش‌های اطلاعات محصول" className="flex gap-gutter-lg border-b border-outline-variant px-gutter-md sm:px-gutter-lg" onKeyDown={(event) => {
              if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
                event.preventDefault()
                const next = selectedTab === 'description' ? 'specifications' : 'description'
                setActiveTab(next)
                document.getElementById(next === 'description' ? descriptionTabId : specificationsTabId)?.focus()
              }
            }}>
              <button id={descriptionTabId} type="button" role="tab" tabIndex={selectedTab === 'description' ? 0 : -1} aria-selected={selectedTab === 'description'} aria-controls={`${descriptionTabId}-panel`} onClick={() => setActiveTab('description')} className={`-mb-px border-b-2 px-gutter-xs py-gutter-sm font-label text-label-md transition-colors focus-visible:outline-2 focus-visible:outline-primary ${selectedTab === 'description' ? 'border-primary text-on-surface' : 'border-transparent text-on-surface-muted hover:text-on-surface'}`}>
                توضیحات
              </button>
              <button id={specificationsTabId} type="button" role="tab" tabIndex={selectedTab === 'specifications' ? 0 : -1} aria-selected={selectedTab === 'specifications'} aria-controls={`${specificationsTabId}-panel`} onClick={() => setActiveTab('specifications')} className={`-mb-px border-b-2 px-gutter-xs py-gutter-sm font-label text-label-md transition-colors focus-visible:outline-2 focus-visible:outline-primary ${selectedTab === 'specifications' ? 'border-primary text-on-surface' : 'border-transparent text-on-surface-muted hover:text-on-surface'}`}>
                مشخصات فنی
              </button>
            </div>
          ) : (
            <div id={titleId} className="border-b border-outline-variant px-gutter-md py-gutter-sm font-label text-label-md text-on-surface sm:px-gutter-lg">
              {hasDescription ? 'توضیحات' : 'مشخصات فنی'}
            </div>
          )}

          {selectedTab === 'description' && hasDescription ? (
            <div id={`${descriptionTabId}-panel`} role={hasSpecifications ? 'tabpanel' : undefined} aria-labelledby={hasSpecifications ? descriptionTabId : undefined} className="px-gutter-md py-gutter-md sm:px-gutter-lg lg:px-gutter-xl">
              <p className="max-w-prose font-body text-body-md leading-7 text-on-surface-muted text-pretty">{description}</p>
            </div>
          ) : null}

          {selectedTab === 'specifications' && hasSpecifications ? (
            <dl id={`${specificationsTabId}-panel`} role={hasDescription ? 'tabpanel' : undefined} aria-labelledby={hasDescription ? specificationsTabId : undefined} className="grid gap-x-gutter-xl px-gutter-md py-gutter-md sm:grid-cols-2 sm:px-gutter-lg lg:px-gutter-xl">
              {specifications.map((specification, index) => (
                <div key={`${specification.label}-${index}`} className="flex items-baseline justify-between gap-gutter-sm border-b border-outline-variant/70 py-gutter-xs last:border-b-0 sm:border-b-0">
                  <dt className="font-body text-body-sm text-on-surface-muted">{specification.label}</dt>
                  <dd className="font-body text-body-sm text-on-surface">{specification.value}</dd>
                </div>
              ))}
            </dl>
          ) : null}
        </div>
      ) : null}

      {shippingNote ? (
        <div className="mx-gutter-md mt-gutter-sm flex items-start gap-gutter-sm border-t border-outline-variant pt-gutter-sm font-body text-body-sm text-on-surface-muted sm:mx-gutter-lg">
          <Icon icon={Truck} size="md" className="mt-0.5 shrink-0 text-on-surface" />
          <span>{shippingNote}</span>
        </div>
      ) : null}
    </section>
  )
}
