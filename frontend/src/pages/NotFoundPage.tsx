import { useNavigate } from 'react-router'
import { Badge } from '@/shared/ui/Badge'
import { Button } from '@/shared/ui/Button'

export function NotFoundPage() {
  const navigate = useNavigate()

  return (
    <section className="mx-auto flex min-h-[60svh] w-full max-w-3xl flex-col items-center justify-center px-page-margin-mobile py-section text-center lg:px-page-margin">
      <Badge variant="rose" size="md">
        ۴۰۴
      </Badge>

      <h1 className="mt-gutter-md font-display text-display-lg-mobile text-on-surface text-balance lg:text-display-lg">
        صفحه پیدا نشد
      </h1>

      <p className="mt-gutter-sm max-w-prose font-body text-body-lg text-on-surface-muted text-pretty">
        نشانی واردشده وجود ندارد یا جابه‌جا شده است.
      </p>

      <Button className="mt-gutter-lg" onClick={() => navigate('/')}>
        بازگشت به خانه
      </Button>
    </section>
  )
}
