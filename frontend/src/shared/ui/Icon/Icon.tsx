import type { LucideIcon, LucideProps } from 'lucide-react'
import { cn } from '@/shared/lib/cn'

const sizeMap = {
  sm: 16,
  md: 20,
  lg: 24,
} as const

export type IconSize = keyof typeof sizeMap | number

export interface IconProps extends Omit<LucideProps, 'size' | 'ref'> {
  icon: LucideIcon
  size?: IconSize
  label?: string
}

export function Icon({
  icon: Glyph,
  size = 'md',
  label,
  className,
  strokeWidth = 1.5,
  ...props
}: IconProps) {
  const resolvedSize = typeof size === 'number' ? size : sizeMap[size]

  return (
    <Glyph
      aria-hidden={label ? undefined : true}
      aria-label={label}
      role={label ? 'img' : undefined}
      focusable="false"
      size={resolvedSize}
      strokeWidth={strokeWidth}
      className={cn('shrink-0', className)}
      {...props}
    />
  )
}
