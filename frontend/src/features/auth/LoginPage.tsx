import { useEffect, useRef, useState } from 'react'
import { formatNumberFa } from '@/shared/lib/format'
import { AuthApiError, requestOtp, verifyOtp } from './auth-service'
import { LoginSuccess } from './components/LoginSuccess'
import { OtpStep } from './components/OtpStep'
import { PhoneStep } from './components/PhoneStep'
import {
  formatIranianMobile,
  normalizeIranianMobile,
  PHONE_INVALID_MESSAGE,
} from './phone'
import { useAuth } from './useAuth'
import type { LoginStep } from './types'

function mapAuthError(error: unknown, step: LoginStep): string {
  if (error instanceof AuthApiError) {
    if (error.status === 0) {
      return 'ارتباط با سرور برقرار نشد. لطفاً اتصال خود را بررسی کنید.'
    }

    if (error.status === 400) {
      return step === 'otp'
        ? 'کد تأیید نادرست یا منقضی شده است. دوباره تلاش کنید یا کد جدید بگیرید.'
        : 'شماره موبایل معتبر نیست یا درخواست قابل پردازش نبود.'
    }

    if (error.status === 403) {
      return 'اعتبار امنیتی نشست منقضی شده است. لطفاً صفحه را دوباره بارگذاری کنید.'
    }

    if (error.status === 429) {
      return error.retryAfterSeconds
        ? `تعداد درخواست‌ها بیش از حد مجاز است. لطفاً ${formatNumberFa(
            error.retryAfterSeconds,
          )} ثانیه دیگر تلاش کنید.`
        : 'تعداد درخواست‌ها بیش از حد مجاز است. لطفاً بعداً تلاش کنید.'
    }

    if (error.status === 503) {
      return 'سرویس ورود موقتاً در دسترس نیست. لطفاً بعداً تلاش کنید.'
    }
  }

  return 'خطایی رخ داد. لطفاً دوباره تلاش کنید.'
}

export function LoginPage() {
  const [step, setStep] = useState<LoginStep>('phone')
  const [phone, setPhone] = useState('')
  const [normalizedPhone, setNormalizedPhone] = useState('')
  const [phoneError, setPhoneError] = useState<string>()
  const [otpDigits, setOtpDigits] = useState<string[]>(() =>
    Array(6).fill(''),
  )
  const [otpError, setOtpError] = useState<string>()
  const [errorMessage, setErrorMessage] = useState<string>()
  const [infoMessage, setInfoMessage] = useState<string>()
  const [isRequesting, setIsRequesting] = useState(false)
  const [isResending, setIsResending] = useState(false)
  const [isVerifying, setIsVerifying] = useState(false)
  const [resendSeconds, setResendSeconds] = useState(0)
  const [otpInputKey, setOtpInputKey] = useState(0)

  const { user: authenticatedUser, setAuthenticatedUser } = useAuth()

  const phoneInputRef = useRef<HTMLInputElement>(null)
  const shouldFocusPhoneRef = useRef(false)

  const otpCode = otpDigits.join('')
  const isOtpComplete = otpDigits.every((digit) => digit !== '')
  const isCountingDown = resendSeconds > 0

  useEffect(() => {
    if (!isCountingDown) return

    const timer = window.setInterval(() => {
      setResendSeconds((current) => Math.max(0, current - 1))
    }, 1000)

    return () => window.clearInterval(timer)
  }, [isCountingDown])

  useEffect(() => {
    if (step === 'phone' && shouldFocusPhoneRef.current) {
      shouldFocusPhoneRef.current = false
      phoneInputRef.current?.focus()
    }
  }, [step])

  function resetOtp() {
    setOtpDigits(Array(6).fill(''))
    setOtpError(undefined)
    setOtpInputKey((current) => current + 1)
  }

  async function handlePhoneSubmit() {
    setPhoneError(undefined)
    setErrorMessage(undefined)
    setInfoMessage(undefined)

    const normalized = normalizeIranianMobile(phone)

    if (!normalized) {
      setPhoneError(PHONE_INVALID_MESSAGE)
      return
    }

    setIsRequesting(true)

    try {
      await requestOtp(normalized)
      setNormalizedPhone(normalized)
      setPhone(formatIranianMobile(normalized))
      resetOtp()
      setResendSeconds(60)
      setStep('otp')
      setInfoMessage(
        `در صورت معتبر بودن شماره، کد تأیید ۶ رقمی به ${formatIranianMobile(
          normalized,
        )} ارسال شد.`,
      )
    } catch (error) {
      setErrorMessage(mapAuthError(error, 'phone'))
    } finally {
      setIsRequesting(false)
    }
  }

  async function handleVerify() {
    setOtpError(undefined)
    setErrorMessage(undefined)

    if (!isOtpComplete) {
      setOtpError('کد ۶ رقمی را کامل وارد کنید.')
      return
    }

    if (!/^\d{6}$/.test(otpCode)) {
      setOtpError('کد تأیید باید فقط شامل ۶ رقم باشد.')
      return
    }

    if (!normalizedPhone) {
      setErrorMessage('شماره موبایل در دسترس نیست. لطفاً دوباره وارد کنید.')
      setStep('phone')
      return
    }

    setIsVerifying(true)

    try {
      const user = await verifyOtp(normalizedPhone, otpCode)
      setAuthenticatedUser(user)
      setErrorMessage(undefined)
      setInfoMessage(undefined)
      setResendSeconds(0)
      setStep('success')
    } catch (error) {
      setErrorMessage(mapAuthError(error, 'otp'))
    } finally {
      setIsVerifying(false)
    }
  }

  async function handleResend() {
    if (
      !normalizedPhone ||
      resendSeconds > 0 ||
      isResending ||
      isVerifying
    ) {
      return
    }

    setIsResending(true)
    setErrorMessage(undefined)
    setInfoMessage(undefined)

    try {
      await requestOtp(normalizedPhone)
      resetOtp()
      setResendSeconds(60)
      setInfoMessage(
        `در صورت معتبر بودن شماره، کد تأیید دوباره به ${formatIranianMobile(
          normalizedPhone,
        )} ارسال شد.`,
      )
    } catch (error) {
      if (
        error instanceof AuthApiError &&
        error.status === 429 &&
        error.retryAfterSeconds
      ) {
        setResendSeconds(error.retryAfterSeconds)
      }
      setErrorMessage(mapAuthError(error, 'otp'))
    } finally {
      setIsResending(false)
    }
  }

  function handleEditPhone() {
    shouldFocusPhoneRef.current = true
    setStep('phone')
    setOtpDigits(Array(6).fill(''))
    setOtpError(undefined)
    setErrorMessage(undefined)
    setInfoMessage(undefined)
    setResendSeconds(0)
  }

  return (
    <section className="mx-auto flex min-h-[60svh] w-full max-w-7xl items-center justify-center px-page-margin-mobile py-section lg:px-page-margin">
      <div className="w-full max-w-md rounded-sm border border-outline-variant bg-surface-white p-gutter-lg lg:p-gutter-xl">
        <div className="flex flex-col items-center gap-gutter-xs border-b border-outline-variant pb-gutter-md text-center">
          <span
            dir="ltr"
            className="font-brand text-brand-wordmark uppercase tracking-widest text-on-surface"
          >
            MEDISA
          </span>
          <span className="font-body text-body-sm text-on-surface-muted">
            «استایل تو، امضای تو»
          </span>
        </div>

        <div className="mt-gutter-lg">
          {step === 'phone' ? (
            <PhoneStep
              phone={phone}
              phoneInputRef={phoneInputRef}
              phoneError={phoneError}
              errorMessage={errorMessage}
              infoMessage={infoMessage}
              isSubmitting={isRequesting}
              onPhoneChange={setPhone}
              onSubmit={handlePhoneSubmit}
            />
          ) : null}

          {step === 'otp' ? (
            <OtpStep
              phoneDisplay={formatIranianMobile(normalizedPhone)}
              otpDigits={otpDigits}
              otpInputKey={otpInputKey}
              otpError={otpError}
              errorMessage={errorMessage}
              infoMessage={infoMessage}
              resendSeconds={resendSeconds}
              isVerifying={isVerifying}
              isResending={isResending}
              onOtpDigitsChange={setOtpDigits}
              onVerify={handleVerify}
              onResend={handleResend}
              onEditPhone={handleEditPhone}
            />
          ) : null}

          {step === 'success' && authenticatedUser ? (
            <LoginSuccess user={authenticatedUser} />
          ) : null}
        </div>
      </div>
    </section>
  )
}
