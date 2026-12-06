import { toEnglishDigits, toPersianDigits } from '@/shared/lib/format'

const IGNORED_SEPARATORS = new Set([
  ' ',
  '\u00a0',
  '\u200c',
  '\u200e',
  '\u200f',
])

const ALLOWED_CHARACTERS = /^[0-9+\-() \u00a0\u200c\u200e\u200f]+$/
const MISPLACED_HYPHEN = /(?<![0-9)])-|-(?![0-9(])/
const PARENTHESIZED_GROUP = /\([0-9]+(?:-[0-9]+)*\)/
const NATIONAL_MOBILE_NUMBER = /^9[0-9]{9}$/

export const PHONE_INVALID_MESSAGE =
  'شماره موبایل معتبر ایران را وارد کنید؛ برای مثال ۰۹۱۲۱۲۳۴۵۶۷.'

export function normalizeIranianMobile(value: string): string | null {
  if (typeof value !== 'string') return null

  const text = toEnglishDigits(value).trim()
  if (!text || text.length > 40) return null
  if (!ALLOWED_CHARACTERS.test(text)) return null

  const compact = Array.from(text)
    .filter((character) => !IGNORED_SEPARATORS.has(character))
    .join('')

  if (
    compact.split('+').length > 2 ||
    (compact.includes('+') && !compact.startsWith('+'))
  ) {
    return null
  }

  const openingParentheses = (compact.match(/\(/g) ?? []).length
  const closingParentheses = (compact.match(/\)/g) ?? []).length

  if (
    openingParentheses !== closingParentheses ||
    openingParentheses > 1
  ) {
    return null
  }

  if (openingParentheses === 1 && !PARENTHESIZED_GROUP.test(compact)) {
    return null
  }

  if (MISPLACED_HYPHEN.test(compact)) return null

  const hasPlus = compact.startsWith('+')
  const digits = compact.replace(/[+()-]/g, '')

  let national: string | null = null

  if (hasPlus) {
    if (digits.length === 12 && digits.startsWith('98')) {
      national = digits.slice(2)
    }
  } else if (digits.length === 14 && digits.startsWith('0098')) {
    national = digits.slice(4)
  } else if (digits.length === 12 && digits.startsWith('98')) {
    national = digits.slice(2)
  } else if (digits.length === 11 && digits.startsWith('0')) {
    national = digits.slice(1)
  } else if (digits.length === 10) {
    national = digits
  }

  if (!national || !NATIONAL_MOBILE_NUMBER.test(national)) return null
  if (national.startsWith('98')) return null

  return `+98${national}`
}

export function formatIranianMobile(value: string): string {
  const national = value.startsWith('+98') ? `0${value.slice(3)}` : value
  return toPersianDigits(national)
}

export function formatOtpCountdown(totalSeconds: number): string {
  const safeSeconds = Math.max(0, Math.floor(totalSeconds))
  const minutes = Math.floor(safeSeconds / 60)
  const seconds = safeSeconds % 60

  return `${toPersianDigits(String(minutes).padStart(2, '0'))}:${toPersianDigits(
    String(seconds).padStart(2, '0'),
  )}`
}
