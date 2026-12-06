import { Badge } from '@/shared/ui/Badge'

export interface ProductAvailabilityBadgeProps {
  isAvailable?: boolean
  stockQuantity?: number
}

export function ProductAvailabilityBadge({
  isAvailable,
  stockQuantity,
}: ProductAvailabilityBadgeProps) {
  if (
    isAvailable === false ||
    (stockQuantity !== undefined && stockQuantity <= 0)
  ) {
    return <Badge variant="neutral">ناموجود</Badge>
  }

  if (stockQuantity !== undefined && stockQuantity <= 5) {
    return <Badge variant="rose">موجودی محدود</Badge>
  }

  if (isAvailable === true) {
    return <Badge variant="sage">موجود</Badge>
  }

  return <Badge variant="outline">وضعیت موجودی نامشخص</Badge>
}
