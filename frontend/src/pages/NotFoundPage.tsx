import { ArrowUpLeft } from 'lucide-react'
import { useNavigate } from 'react-router'
import { Button } from '@/shared/ui/Button'

export function NotFoundPage() {
  const navigate = useNavigate()

  return (
    <section className="container-editorial flex min-h-[70svh] flex-col items-center justify-center py-section text-center">
      <span className="editorial-serif text-[clamp(5rem,18vw,12rem)] leading-none text-on-surface/10">
        404
      </span>
      <span className="eyebrow mt-gutter-md">PAGE NOT FOUND</span>
      <h1 className="editorial-title mt-gutter-sm text-display-lg-mobile text-on-surface lg:text-display-lg">
        صفحه پیدا نشد
      </h1>
      <p className="mt-gutter-sm max-w-prose font-body text-body-lg text-on-surface-muted text-pretty">
        نشانی واردشده وجود ندارد یا جابه‌جا شده است. از کالکشن مدیسا شروع کن.
      </p>
      <div className="mt-gutter-lg flex flex-wrap items-center justify-center gap-gutter-md">
        <Button onClick={() => navigate('/')}>
          بازگشت به خانه
          <ArrowUpLeft aria-hidden="true" size={15} />
        </Button>
        <Button variant="secondary" onClick={() => navigate('/catalog')}>
          مرور کاتالوگ
        </Button>
      </div>
    </section>
  )
}
