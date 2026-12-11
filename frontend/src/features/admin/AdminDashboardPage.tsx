
import { ShieldCheck, UserRound } from 'lucide-react'
import { Link } from 'react-router'
import { useAuth } from '@/features/auth/useAuth'
import { AdminPageHeader } from './components/AdminPageHeader'

export function AdminDashboardPage() {
  const { user } = useAuth()

  return (
    <section>
      <AdminPageHeader
        eyebrow="نمای کلی فروشگاه"
        title="داشبورد مدیریت"
        description={`خوش آمدید${user?.first_name ? `، ${user.first_name}` : ''}. از این بخش می‌توانید عملیات فروشگاه را مدیریت کنید.`}
      />

      <div className="admin-content">
        <div className="grid gap-5 xl:grid-cols-2">
          <section className="admin-card">
            <div className="flex items-center gap-3">
              <div className="flex size-10 items-center justify-center bg-dusty-pink-tint text-dusty-pink-deep">
                <UserRound size={19} />
              </div>
              <div>
                <h2 className="admin-card-title">حساب کاربری</h2>
                <p className="admin-card-description">
                  اطلاعات حساب واردشده به پنل
                </p>
              </div>
            </div>

            <dl className="admin-account-grid">
              <div>
                <dt className="admin-account-label">نام کاربر</dt>
                <dd className="admin-account-value">
                  {user?.first_name || '—'}
                </dd>
              </div>

              <div>
                <dt className="admin-account-label">شماره موبایل</dt>
                <dd dir="ltr" className="admin-account-value text-right">
                  {user?.phone_number || '—'}
                </dd>
              </div>

              <div>
                <dt className="admin-account-label">سطح دسترسی</dt>
                <dd className="admin-account-value">
                  {user?.is_superuser ? 'مدیر کل' : 'کارمند'}
                </dd>
              </div>

              <div>
                <dt className="admin-account-label">تعداد مجوزها</dt>
                <dd className="admin-account-value">
                  {user?.permissions.length ?? 0}
                </dd>
              </div>
            </dl>
          </section>

          <section className="admin-card">
            <div className="flex items-center gap-3">
              <div className="flex size-10 items-center justify-center bg-soft-sage-tint text-soft-sage-deep">
                <ShieldCheck size={19} />
              </div>
              <div>
                <h2 className="admin-card-title">دسترسی سریع</h2>
                <p className="admin-card-description">
                  ورود به بخش‌های فعال پنل
                </p>
              </div>
            </div>

            <div className="mt-6">
              <Link
                to="/admin/products"
                className="flex min-h-12 items-center justify-between border border-outline-variant px-4 text-body-sm transition-colors hover:border-dusty-pink hover:bg-dusty-pink-tint"
              >
                <span>مدیریت محصولات</span>
                <span aria-hidden="true">←</span>
              </Link>
            </div>
          </section>
        </div>

        <div className="mt-5 border border-dashed border-outline-variant bg-surface-container-low px-5 py-6">
          <h2 className="text-sm font-semibold">عملیات فروشگاه</h2>
          <p className="mt-2 max-w-2xl text-body-sm leading-7 text-on-surface-muted">
            شاخص‌های فروش، سفارش‌ها، موجودی انبار و فعالیت‌های اخیر پس از
            تکمیل API و صفحات عملیاتی مربوطه در این بخش نمایش داده خواهند شد.
          </p>
        </div>
      </div>
    </section>
  )
}
