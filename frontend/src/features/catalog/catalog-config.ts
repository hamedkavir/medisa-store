export interface CatalogCategory {
  id: string
  label: string
  group?: string
}

export const catalogCategories: CatalogCategory[] = [
  { id: 'all', label: 'همه پوشاک' },
  { id: 'outerwear', label: 'مانتو و کت', group: 'outerwear' },
  { id: 'tops', label: 'پیراهن و بلوز', group: 'tops' },
  { id: 'bottoms', label: 'شلوار و دامن', group: 'bottoms' },
  { id: 'accessories', label: 'اکسسوری', group: 'accessories' },
  { id: 'sale', label: 'تخفیف‌ها', group: 'sale' },
]

export interface SizeOption {
  id: string
  label: string
}

export const sizeOptions: SizeOption[] = [
  { id: 'xs', label: 'XS' },
  { id: 's', label: 'S' },
  { id: 'm', label: 'M' },
  { id: 'l', label: 'L' },
  { id: 'xl', label: 'XL' },
  { id: 'xxl', label: 'XXL' },
  { id: 'free', label: 'سایز آزاد' },
]

export interface ColorOption {
  id: string
  label: string
  swatch: string
}

export const colorOptions: ColorOption[] = [
  { id: 'black', label: 'مشکی', swatch: '#272727' },
  { id: 'white', label: 'سفید', swatch: '#FFFFFF' },
  { id: 'ivory', label: 'شیری', swatch: '#F4EFE8' },
  { id: 'rose', label: 'رز', swatch: '#D6A6A6' },
  { id: 'sage', label: 'مریم‌گلی', swatch: '#A9B7A1' },
  { id: 'gray', label: 'طوسی', swatch: '#8A8A8A' },
  { id: 'brown', label: 'قهوه‌ای', swatch: '#6B4F3A' },
  { id: 'blue', label: 'آبی', swatch: '#5B7C99' },
]

export type CatalogSort = 'newest' | 'price-asc' | 'price-desc' | 'name-asc'

export const sortOptions: Array<{ value: CatalogSort; label: string }> = [
  { value: 'newest', label: 'جدیدترین' },
  { value: 'price-asc', label: 'ارزان‌ترین' },
  { value: 'price-desc', label: 'گران‌ترین' },
  { value: 'name-asc', label: 'نام: الف تا ی' },
]

export function normalizeSort(value: string | null): CatalogSort {
  const match = sortOptions.find((option) => option.value === value)
  return match?.value ?? 'newest'
}
