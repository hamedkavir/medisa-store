import type { Ref } from 'react'
import { Info } from 'lucide-react'
import { Button } from '@/shared/ui/Button'
import { Icon } from '@/shared/ui/Icon'
import { Input } from '@/shared/ui/Input'
import { AuthBanner } from './AuthBanner'

export interface PhoneStepProps {
  phone: string
  phoneInputRef: Ref<HTMLInputElement>
  phoneError?: string
  errorMessage?: string
  infoMessage?: string
  isSubmitting: boolean
  onPhoneChange: (value: string) => void
  onSubmit: () => void
}

export function PhoneStep({
  phone,
  phoneInputRef,
  phoneError,
  errorMessage,
  infoMessage,
  isSubmitting,
  onPhoneChange,
  onSubmit,
}: PhoneStepProps) {
  return (
    <div className="flex flex-col gap-gutter-md">
      <div className="flex flex-col gap-gutter-xs">
        <h1 className="editorial-title text-headline-md text-on-surface">
          ورود یا ثبت‌نام
        </h1>
        <p className="font-body text-body-sm text-on-surface-muted">
          برای ورود به حساب مدیسا، شماره موبایل خود را وارد کنید تا کد تأیید ۶
          رقمی برایتان پیامک شود.
        </p>
      </div>

      {infoMessage ? (
        <AuthBanner tone="success">{infoMessage}</AuthBanner>
      ) : null}
      {errorMessage ? (
        <AuthBanner tone="error">{errorMessage}</AuthBanner>
      ) : null}

      <form
        onSubmit={(event) => {
          event.preventDefault()
          onSubmit()
        }}
        className="flex flex-col gap-gutter-md"
      >
        <Input
          ref={phoneInputRef}
          label="شماره موبایل"
          type="tel"
          inputMode="tel"
          autoComplete="tel"
          dir="ltr"
          className="text-left"
          placeholder="۰۹۱۲۱۲۳۴۵۶۷"
          helperText="مثال: ۰۹۱۲۱۲۳۴۵۶۷"
          value={phone}
          onChange={(event) => onPhoneChange(event.target.value)}
          error={phoneError}
          disabled={isSubmitting}
          required
        />

        <Button
          type="submit"
          size="lg"
          fullWidth
          isLoading={isSubmitting}
        >
          دریافت کد تأیید
        </Button>
      </form>

      <p className="flex items-start gap-gutter-xs font-body text-body-sm text-on-surface-muted">
        <Icon icon={Info} size="sm" className="mt-0.5 shrink-0" />
        <span>
          اگر حساب کاربری نداشته باشی، پس از تأیید کد به‌صورت خودکار ساخته
          می‌شود.
        </span>
      </p>
    </div>
  )
}
