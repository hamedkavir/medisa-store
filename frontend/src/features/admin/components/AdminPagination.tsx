import { formatNumberFa } from '@/shared/lib/format'
import { Button } from '@/shared/ui/Button'

type AdminPaginationProps = {
  page: number
  hasNext: boolean
  count: number
  disabled?: boolean
  onPageChange: (page: number) => void
}

export function AdminPagination({ page, hasNext, count, disabled = false, onPageChange }: AdminPaginationProps) {
  return (
    <nav
      aria-label="صفحه‌بندی"
      className="flex flex-wrap items-center justify-between gap-3 border-t border-outline-variant px-5 py-3 text-body-sm"
    >
      <span className="text-on-surface-muted">
        مجموع: {formatNumberFa(count)} · صفحه {formatNumberFa(page)}
      </span>
      <div className="flex gap-2">
        <Button size="sm" variant="secondary" disabled={disabled || page <= 1} onClick={() => onPageChange(page - 1)}>
          قبلی
        </Button>
        <Button size="sm" variant="secondary" disabled={disabled || !hasNext} onClick={() => onPageChange(page + 1)}>
          بعدی
        </Button>
      </div>
    </nav>
  )
}
