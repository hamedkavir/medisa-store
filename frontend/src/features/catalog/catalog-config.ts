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
