import { useAuth } from '@/features/auth/useAuth'

export function AdminDashboardPage() {
  const { user } = useAuth()

  return (
    <section className="flex flex-col gap-gutter-md">
      <div>
        <p className="eyebrow">MEDISA / ADMIN</p>

        <h1 className="mt-gutter-sm font-display text-display-lg-mobile text-on-surface lg:text-display-lg">
          داشبورد مدیریت
        </h1>

        <p className="mt-gutter-sm font-body text-body-md text-on-surface-muted">
          خوش آمدید
          {user?.first_name ? `، ${user.first_name}` : ''}.
        </p>
      </div>

      <div className="border border-outline-variant bg-surface-white p-gutter-lg">
        <h2 className="font-label text-title-md text-on-surface">
          حساب کاربری
        </h2>

        <dl className="mt-gutter-md grid gap-gutter-md sm:grid-cols-2">
          <div>
            <dt className="text-body-sm text-on-surface-muted">
              شماره موبایل
            </dt>
            <dd dir="ltr" className="mt-1 text-body-md">
              {user?.phone_number}
            </dd>
          </div>

          <div>
            <dt className="text-body-sm text-on-surface-muted">
              سطح دسترسی
            </dt>
            <dd className="mt-1 text-body-md">
              {user?.is_superuser ? 'مدیر کل' : 'کارمند'}
            </dd>
          </div>

          <div>
            <dt className="text-body-sm text-on-surface-muted">
              مجوزهای دریافتی
            </dt>
            <dd className="mt-1 text-body-md">
              {user?.permissions.length ?? 0}
            </dd>
          </div>
        </dl>
      </div>

      <p className="font-body text-body-sm text-on-surface-muted">
        بخش‌های عملیاتی مدیریت در مراحل بعدی توسعه اضافه خواهند شد.
      </p>
    </section>
  )
}