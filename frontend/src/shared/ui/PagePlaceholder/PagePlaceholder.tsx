import type { ReactNode } from 'react'
import { Badge } from '@/shared/ui/Badge'

export interface PagePlaceholderProps {
  eyebrow?: string
  title: string
  description: string
  note?: string
  children?: ReactNode
}

export function PagePlaceholder({
  eyebrow,
  title,
  description,
  note = 'این بخش در بسته‌های بعدی تکمیل می‌شود.',
  children,
}: PagePlaceholderProps) {
  return (
    <section className="mx-auto w-full max-w-7xl px-page-margin-mobile py-section lg:px-page-margin">
      <div className="grid gap-gutter-xl lg:grid-cols-12 lg:items-start">
        <div className="flex flex-col items-start gap-gutter-md lg:col-span-7">
          {eyebrow ? <Badge variant="sage">{eyebrow}</Badge> : null}

          <h1 className="font-display text-display-lg-mobile text-on-surface text-balance lg:text-display-lg">
            {title}
          </h1>

          <p className="max-w-prose font-body text-body-lg text-on-surface-muted text-pretty">
            {description}
          </p>

          {children}
        </div>

        <aside className="border border-outline-variant bg-surface-white p-gutter-lg lg:col-span-5">
          <span
            dir="ltr"
            className="font-brand text-brand-wordmark-mobile uppercase tracking-widest text-on-surface"
          >
            MEDISA
          </span>
          <p className="mt-gutter-md font-body text-body-md text-on-surface-muted">
            {note}
          </p>
        </aside>
      </div>
    </section>
  )
}
