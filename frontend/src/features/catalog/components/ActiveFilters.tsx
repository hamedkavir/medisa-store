import { X } from 'lucide-react'
import { Icon } from '@/shared/ui/Icon'

export interface ActiveFilterChip {
  id: string
  label: string
  onRemove: () => void
}

export interface ActiveFiltersProps {
  chips: ActiveFilterChip[]
  onClearAll: () => void
}

export function ActiveFilters({ chips, onClearAll }: ActiveFiltersProps) {
  if (chips.length === 0) return null

  return (
    <div className="flex flex-wrap items-center gap-gutter-xs">
      {chips.map((chip) => (
        <button
          key={chip.id}
          type="button"
          onClick={chip.onRemove}
          aria-label={`حذف فیلتر ${chip.label}`}
          className="inline-flex items-center gap-gutter-xs rounded-sm border border-outline-variant bg-surface-white px-gutter-sm py-gutter-xs font-label text-label-sm text-on-surface transition-colors duration-state-change hover:border-primary"
        >
          <span>{chip.label}</span>
          <Icon icon={X} size="sm" />
        </button>
      ))}

      <button
        type="button"
        onClick={onClearAll}
        className="px-gutter-xs font-label text-label-sm text-on-surface-muted underline-offset-4 transition-colors duration-state-change hover:text-on-surface hover:underline"
      >
        پاک کردن همه
      </button>
    </div>
  )
}
