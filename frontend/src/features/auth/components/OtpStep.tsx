import { Button } from '@/shared/ui/Button'
import { formatOtpCountdown } from '../phone'
import { AuthBanner } from './AuthBanner'
import { OtpInput } from './OtpInput'

export interface OtpStepProps {
  phoneDisplay: string
  otpDigits: string[]
  otpInputKey: number
  otpError?: string
  errorMessage?: string
  infoMessage?: string
  resendSeconds: number
  isVerifying: boolean
  isResending: boolean
  onOtpDigitsChange: (digits: string[]) => void
  onVerify: () => void
  onResend: () => void
  onEditPhone: () => void
}

export function OtpStep({
  phoneDisplay,
  otpDigits,
  otpInputKey,
  otpError,
  errorMessage,
  infoMessage,
  resendSeconds,
  isVerifying,
  isResending,
  onOtpDigitsChange,
  onVerify,
  onResend,
  onEditPhone,
}: OtpStepProps) {
  const displayedError = otpError ?? errorMessage

  return (
    <div className="flex flex-col gap-gutter-md">
      <div className="flex flex-col gap-gutter-xs">
        <h1 className="editorial-title text-headline-md text-on-surface">
          کد تأیید را وارد کنید
        </h1>
        <p className="font-body text-body-sm text-on-surface-muted">
          کد تأیید ۶ رقمی ارسال‌شده به{' '}
          <span className="font-label text-label-md text-on-surface tabular-nums">
            {phoneDisplay}
          </span>{' '}
          را وارد کنید.
        </p>
      </div>

      {infoMessage ? (
        <AuthBanner tone="success">{infoMessage}</AuthBanner>
      ) : null}
      {displayedError ? (
        <AuthBanner tone="error">{displayedError}</AuthBanner>
      ) : null}

      <form
        onSubmit={(event) => {
          event.preventDefault()
          onVerify()
        }}
        className="flex flex-col gap-gutter-md"
      >
        <fieldset className="flex flex-col gap-gutter-xs">
          <legend className="mb-gutter-xs font-label text-label-md text-on-surface">
            کد تأیید پیامکی
          </legend>
          <OtpInput
            key={otpInputKey}
            value={otpDigits}
            onChange={onOtpDigitsChange}
            disabled={isVerifying}
            hasError={Boolean(displayedError)}
            autoFocus
          />
        </fieldset>

        <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
          <button
            type="button"
            onClick={onEditPhone}
            disabled={isVerifying || isResending}
            className="font-label text-label-md text-dusty-pink-deep underline-offset-4 transition-colors duration-state-change hover:underline disabled:cursor-not-allowed disabled:opacity-50"
          >
            ویرایش شماره موبایل
          </button>

          {resendSeconds > 0 ? (
            <span className="font-body text-body-sm text-on-surface-muted tabular-nums">
              ارسال مجدد تا {formatOtpCountdown(resendSeconds)}
            </span>
          ) : (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              isLoading={isResending}
              disabled={isVerifying}
              onClick={onResend}
            >
              ارسال مجدد کد
            </Button>
          )}
        </div>

        <Button
          type="submit"
          size="lg"
          fullWidth
          isLoading={isVerifying}
          disabled={isResending}
        >
          تأیید و ورود
        </Button>
      </form>

      <p className="font-body text-body-sm text-on-surface-muted">
        اگر حساب کاربری نداشتی، پس از تأیید همین کد به‌صورت خودکار ساخته
        می‌شود.
      </p>
    </div>
  )
}
