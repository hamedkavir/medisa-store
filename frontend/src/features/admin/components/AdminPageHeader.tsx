
import type { ReactNode } from 'react'

type AdminPageHeaderProps = {
  title: string
  description?: string
  eyebrow?: string
  actions?: ReactNode
}

export function AdminPageHeader({
  title,
  description,
  eyebrow = 'مدیریت فروشگاه',
  actions,
}: AdminPageHeaderProps) {
  return (
    <div className="admin-page-header">
      <div className="min-w-0">
        <p className="admin-page-eyebrow">{eyebrow}</p>
        <h1 className="admin-page-title">{title}</h1>

        {description ? (
          <p className="admin-page-description">{description}</p>
        ) : null}
      </div>

      {actions ? (
        <div className="admin-page-actions">{actions}</div>
      ) : null}
    </div>
  )
}
