const PERSIAN_DIGITS = ['۰', '۱', '۲', '۳', '۴', '۵', '۶', '۷', '۸', '۹']

export function toPersianDigits(input: string | number): string {
  return String(input).replace(/[0-9]/g, (digit) => {
    return PERSIAN_DIGITS[Number(digit)] ?? digit
  })
}

export function toEnglishDigits(input: string): string {
  return input
    .replace(/[۰-۹]/g, (digit) => {
      return String(digit.charCodeAt(0) - 0x06f0)
    })
    .replace(/[٠-٩]/g, (digit) => {
      return String(digit.charCodeAt(0) - 0x0660)
    })
}

export const normalizeDigits = toEnglishDigits

export function formatNumberFa(value: number): string {
  const safeValue = Number.isFinite(value) ? Math.round(value) : 0
  const sign = safeValue < 0 ? '−' : ''
  const grouped = Math.abs(safeValue).toLocaleString('en-US')
  return `${sign}${toPersianDigits(grouped)}`
}

export function formatToman(value: number): string {
  return `${formatNumberFa(value)} تومان`
}

export function parseNumericInput(value: string): number {
  const cleaned = toEnglishDigits(value).replace(/[^\d]/g, '')
  return cleaned ? Number(cleaned) : 0
}
