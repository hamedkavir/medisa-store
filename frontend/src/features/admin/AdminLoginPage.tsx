import { useState, type FormEvent } from 'react'
import { Navigate, useNavigate } from 'react-router'
import { AuthApiError, loginStaff } from '@/features/auth/auth-service'
import { useAuth } from '@/features/auth/useAuth'
import { Button } from '@/shared/ui/Button'
import { Input } from '@/shared/ui/Input'

function getLoginError(error: unknown): string {
  if (error instanceof AuthApiError) {
    if (error.status === 0) {
      return 'ارتباط با سرور برقرار نشد. اتصال خود را بررسی کنید.'
    }

    if (error.status === 400) {
      return 'شماره موبایل یا رمز عبور صحیح نیست.'
    }

    if (error.status === 403) {
      return 'اعتبار امنیتی نشست معتبر نیست. صفحه را تازه‌سازی کنید.'
    }

    if (error.status === 429) {
      return error.retryAfterSeconds
        ? `تعداد تلاش‌ها بیش از حد مجاز است. ${error.retryAfterSeconds} ثانیه دیگر تلاش کنید.`
        : 'تعداد تلاش‌ها بیش از حد مجاز است. بعداً تلاش کنید.'
    }

    if (error.status === 503) {
      return 'سرویس ورود موقتاً در دسترس نیست.'
    }
  }

  return 'خطایی رخ داد. لطفاً دوباره تلاش کنید.'
}

export function AdminLoginPage() {
  const navigate = useNavigate()
  const { user, status, isLoading, setAuthenticatedUser } = useAuth()

  const [phoneNumber, setPhoneNumber] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string>()
  const [isSubmitting, setIsSubmitting] = useState(false)

  if (!isLoading && status === 'authenticated' && user?.is_staff) {
    return <Navigate to="/admin" replace />
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(undefined)
    setIsSubmitting(true)

    try {
      const authenticatedUser = await loginStaff(phoneNumber, password)

      setAuthenticatedUser(authenticatedUser)
      navigate('/admin', { replace: true })
    } catch (loginError) {
      setError(getLoginError(loginError))
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <main
      dir="rtl"
      className="flex min-h-svh items-center justify-center bg-surface px-gutter-md py-section"
    >
      <section className="w-full max-w-md border border-outline-variant bg-surface-white p-gutter-lg sm:p-section">
        <div className="mb-section text-center">
          <span
            dir="ltr"
            className="editorial-serif text-3xl tracking-[0.2em] text-on-surface"
          >
            MEDISA
          </span>

          <h1 className="mt-gutter-lg font-display text-title-xl text-on-surface">
            ورود به پنل مدیریت
          </h1>

          <p className="mt-gutter-sm font-body text-body-sm text-on-surface-muted">
            برای ادامه، اطلاعات حساب کارمندی خود را وارد کنید.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="flex flex-col gap-gutter-md">
          <Input
            label="شماره موبایل"
            type="tel"
            inputMode="tel"
            autoComplete="username"
            dir="ltr"
            value={phoneNumber}
            onChange={(event) => setPhoneNumber(event.target.value)}
            required
            disabled={isSubmitting}
            placeholder="09xxxxxxxxx"
          />

          <Input
            label="رمز عبور"
            type="password"
            autoComplete="current-password"
            dir="ltr"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            required
            disabled={isSubmitting}
          />

          {error ? (
            <p role="alert" className="font-body text-body-sm text-error">
              {error}
            </p>
          ) : null}

          <Button
            type="submit"
            fullWidth
            isLoading={isSubmitting}
            disabled={!phoneNumber.trim() || !password}
          >
            ورود
          </Button>
        </form>

        <p className="mt-gutter-lg text-center">
          <a
            href="/"
            className="font-body text-body-sm text-on-surface-muted hover:text-on-surface"
          >
            بازگشت به فروشگاه
          </a>
        </p>
      </section>
    </main>
  )
}