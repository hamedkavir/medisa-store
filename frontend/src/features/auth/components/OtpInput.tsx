import { useRef } from 'react'
import type {
  ChangeEvent,
  ClipboardEvent,
  KeyboardEvent,
} from 'react'
import { cn } from '@/shared/lib/cn'
import { toEnglishDigits, toPersianDigits } from '@/shared/lib/format'

const OTP_LENGTH = 6

export interface OtpInputProps {
  value: string[]
  onChange: (digits: string[]) => void
  disabled?: boolean
  hasError?: boolean
  autoFocus?: boolean
}

export function OtpInput({
  value,
  onChange,
  disabled = false,
  hasError = false,
  autoFocus = false,
}: OtpInputProps) {
  const inputsRef = useRef<Array<HTMLInputElement | null>>([])
  const digits = Array.from(
    { length: OTP_LENGTH },
    (_, index) => value[index] ?? '',
  )

  function updateDigits(nextDigits: string[]) {
    onChange(nextDigits.slice(0, OTP_LENGTH))
  }

  function setDigit(index: number, digit: string) {
    const nextDigits = [...digits]
    nextDigits[index] = digit
    updateDigits(nextDigits)
  }

  function focusInput(index: number) {
    const safeIndex = Math.max(0, Math.min(OTP_LENGTH - 1, index))
    const input = inputsRef.current[safeIndex]
    input?.focus()
    input?.select()
  }

  function handleChange(index: number, event: ChangeEvent<HTMLInputElement>) {
    const raw = toEnglishDigits(event.target.value).replace(/\D/g, '')

    if (!raw) {
      setDigit(index, '')
      return
    }

    const nextDigits = [...digits]
    for (
      let offset = 0;
      offset < raw.length && index + offset < OTP_LENGTH;
      offset += 1
    ) {
      nextDigits[index + offset] = raw[offset] ?? ''
    }

    updateDigits(nextDigits)
    focusInput(Math.min(OTP_LENGTH - 1, index + raw.length))
  }

  function handleKeyDown(
    index: number,
    event: KeyboardEvent<HTMLInputElement>,
  ) {
    if (event.key === 'Backspace') {
      event.preventDefault()
      if (digits[index]) {
        setDigit(index, '')
        return
      }
      if (index > 0) {
        setDigit(index - 1, '')
        focusInput(index - 1)
      }
      return
    }

    if (event.key === 'ArrowLeft') {
      event.preventDefault()
      focusInput(index - 1)
    }

    if (event.key === 'ArrowRight') {
      event.preventDefault()
      focusInput(index + 1)
    }
  }

  function handlePaste(
    index: number,
    event: ClipboardEvent<HTMLInputElement>,
  ) {
    const raw = toEnglishDigits(
      event.clipboardData.getData('text'),
    ).replace(/\D/g, '')

    if (!raw) return

    event.preventDefault()
    const nextDigits = [...digits]
    for (
      let offset = 0;
      offset < raw.length && index + offset < OTP_LENGTH;
      offset += 1
    ) {
      nextDigits[index + offset] = raw[offset] ?? ''
    }

    updateDigits(nextDigits)
    focusInput(Math.min(OTP_LENGTH - 1, index + raw.length))
  }

  return (
    <div dir="ltr" className="grid grid-cols-6 gap-gutter-xs">
      {digits.map((digit, index) => (
        <input
          key={index}
          ref={(element) => {
            inputsRef.current[index] = element
          }}
          type="text"
          inputMode="numeric"
          pattern="[0-9]*"
          maxLength={1}
          autoComplete={index === 0 ? 'one-time-code' : 'off'}
          autoFocus={autoFocus && index === 0}
          value={digit}
          onChange={(event) => handleChange(index, event)}
          onKeyDown={(event) => handleKeyDown(index, event)}
          onPaste={(event) => handlePaste(index, event)}
          onFocus={(event) => event.target.select()}
          disabled={disabled}
          aria-label={`رقم ${toPersianDigits(index + 1)}`}
          aria-invalid={hasError || undefined}
          className={cn(
            'h-12 w-full rounded-sm border bg-surface-white text-center font-title text-title-lg text-on-surface tabular-nums transition-colors duration-state-change focus:border-primary focus:outline-none focus-visible:ring-1 focus-visible:ring-primary disabled:cursor-not-allowed disabled:bg-surface-container disabled:text-on-surface-muted',
            hasError
              ? 'border-error'
              : digit
                ? 'border-primary'
                : 'border-outline-variant',
          )}
        />
      ))}
    </div>
  )
}
