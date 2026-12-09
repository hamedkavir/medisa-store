import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { ArrowUpLeft, MapPin, Package, ReceiptText } from 'lucide-react'
import { api, apiForm, apiList, ApiError } from '@/shared/lib/api'
import { formatToman } from '@/shared/lib/format'
import { useAuth } from '@/features/auth/useAuth'
import { Button } from '@/shared/ui/Button'
import { Icon } from '@/shared/ui/Icon'

type Order = {
  id: string
  order_number: number
  status: string
  payment_method: string
  total_toman: number
  created_at: string
}

type OrderDetail = Order & {
  items: {
    id: string
    product_name_snapshot: string
    sku_snapshot: string
    variant_name_snapshot: string
    quantity: number
    unit_price_toman: number
    line_total_toman: number
  }[]
  address: { province: string; city: string; district: string; street: string; plaque: string }
  payments: {
    id: string
    status: string
    attempt_number: number
    amount_toman: number
    can_retry: boolean
  }[]
  card_transfer_submissions: {
    id: string
    approved: boolean | null
    transferred_amount_toman: number
    created_at: string
  }[]
}

const statusText: Record<string, string> = {
  placed: 'ثبت‌شده',
  confirmed: 'تأییدشده',
  preparing: 'در حال آماده‌سازی',
  cancelled: 'لغوشده',
}
const paymentStatusText: Record<string, string> = {
  pending: 'در انتظار پرداخت',
  initiated: 'ارجاع به درگاه',
  pending_review: 'در انتظار بررسی رسید',
  succeeded: 'پرداخت‌شده',
  failed: 'ناموفق',
  rejected: 'ردشده',
  expired: 'منقضی',
  cancelled: 'لغوشده',
}
const paymentMethodText: Record<string, string> = {
  online: 'پرداخت آنلاین',
  card_to_card: 'کارت‌به‌کارت',
  cod: 'پرداخت هنگام تحویل',
}

function Breadcrumb({ children }: { children: ReactNode }) {
  return <nav aria-label="مسیر صفحه" className="breadcrumb">{children}</nav>
}

function AccountPageHeading({ eyebrow, children }: { eyebrow: string; children: ReactNode }) {
  return (
    <header className="page-header mt-gutter-md flex flex-col gap-gutter-xs">
      <span className="eyebrow">{eyebrow}</span>
      <h1 className="editorial-title text-display-lg-mobile text-on-surface lg:text-display-lg">{children}</h1>
    </header>
  )
}

function StatusPill({ children, tone = 'neutral' }: { children: string; tone?: 'neutral' | 'sage' | 'pink' }) {
  const toneClass = tone === 'sage'
    ? 'bg-soft-sage-tint text-soft-sage-deep'
    : tone === 'pink'
      ? 'bg-dusty-pink-tint text-dusty-pink-deep'
      : 'bg-surface-container text-on-surface-muted'
  return <span className={`inline-flex min-h-7 items-center rounded-full px-gutter-sm font-label text-label-sm ${toneClass}`}>{children}</span>
}

function orderStatusTone(status: string): 'neutral' | 'sage' | 'pink' {
  if (status === 'confirmed' || status === 'preparing') return 'sage'
  if (status === 'cancelled') return 'pink'
  return 'neutral'
}

export function OrdersPage() {
  const { isAuthenticated, isLoading } = useAuth()
  const [orders, setOrders] = useState<Order[]>([])
  const [state, setState] = useState<'loading' | 'success' | 'error'>('loading')

  useEffect(() => {
    if (isLoading || !isAuthenticated) return
    let active = true
    apiList<Order>('/orders/')
      .then((data) => {
        if (active) {
          setOrders(data)
          setState('success')
        }
      })
      .catch(() => { if (active) setState('error') })
    return () => { active = false }
  }, [isAuthenticated, isLoading])

  if (!isLoading && !isAuthenticated) {
    return (
      <section className="container-editorial page-shell max-w-5xl">
        <AccountPageHeading eyebrow="ACCOUNT / ORDERS">سفارش‌های من</AccountPageHeading>
        <div className="mt-gutter-lg flex flex-col items-start gap-gutter-sm rounded-sm border border-outline-variant bg-surface-white p-gutter-lg">
          <p className="font-body text-body-md text-on-surface-muted">برای مشاهده تاریخچه سفارش‌ها وارد حساب کاربری شوید.</p>
          <Link to="/login" className="link-editorial inline-flex items-center gap-1 text-on-surface">ورود به حساب <Icon icon={ArrowUpLeft} size="sm" /></Link>
        </div>
      </section>
    )
  }

  return (
    <section className="container-editorial page-shell max-w-5xl">
      <Breadcrumb><Link to="/">خانه</Link><span aria-hidden="true">/</span><Link to="/account">حساب کاربری</Link><span aria-hidden="true">/</span><span className="text-on-surface">سفارش‌ها</span></Breadcrumb>
      <AccountPageHeading eyebrow="ACCOUNT / ORDERS">سفارش‌های من</AccountPageHeading>

      {state === 'loading' ? (
        <div role="status" className="mt-gutter-lg flex flex-col gap-gutter-sm">
          <span className="sr-only">در حال دریافت سفارش‌ها…</span>
          {[0, 1, 2].map((item) => <div key={item} className="h-24 animate-pulse rounded-sm bg-surface-container" />)}
        </div>
      ) : null}
      {state === 'error' ? <p role="alert" className="mt-gutter-lg rounded-sm border border-error/25 bg-error-container p-gutter-md font-body text-body-sm text-error">دریافت سفارش‌ها انجام نشد. صفحه را دوباره بارگذاری کنید.</p> : null}
      {state === 'success' && orders.length === 0 ? (
        <div className="mt-gutter-lg flex flex-col items-center gap-gutter-sm rounded-sm border border-dashed border-outline-variant bg-surface-white px-gutter-lg py-gutter-xl text-center">
          <span className="inline-flex size-11 items-center justify-center rounded-full bg-surface-container text-on-surface-muted"><Icon icon={Package} size="md" /></span>
          <h2 className="font-title text-title-md text-on-surface">هنوز سفارشی ثبت نشده است</h2>
          <p className="font-body text-body-sm text-on-surface-muted">سفارش‌های ثبت‌شده در این بخش نمایش داده می‌شوند.</p>
          <Link to="/catalog" className="link-editorial mt-gutter-xs text-on-surface">مرور محصولات</Link>
        </div>
      ) : null}

      {state === 'success' && orders.length > 0 ? (
        <div className="mt-gutter-lg flex flex-col gap-gutter-sm">
          {orders.map((order) => (
            <Link key={order.id} to={`/account/orders/${order.id}`} className="group grid gap-gutter-sm rounded-sm border border-outline-variant bg-surface-white p-gutter-md transition-colors hover:border-primary/60 hover:bg-surface-container-low focus-visible:outline-2 focus-visible:outline-primary sm:grid-cols-[minmax(0,1fr)_auto_auto] sm:items-center sm:gap-gutter-lg">
              <span className="flex min-w-0 items-center gap-gutter-sm">
                <span className="inline-flex size-10 shrink-0 items-center justify-center bg-surface-container text-on-surface-muted"><Icon icon={Package} size="sm" /></span>
                <span className="min-w-0">
                  <span className="block font-title text-title-md text-on-surface">سفارش {order.order_number.toLocaleString('fa-IR')}</span>
                  <time className="mt-1 block font-body text-label-sm text-on-surface-muted" dateTime={order.created_at}>{new Date(order.created_at).toLocaleDateString('fa-IR')}</time>
                </span>
              </span>
              <StatusPill tone={orderStatusTone(order.status)}>{statusText[order.status] ?? order.status}</StatusPill>
              <span className="flex items-center justify-between gap-gutter-sm sm:justify-end">
                <span className="font-label text-label-md text-on-surface tabular-nums">{formatToman(order.total_toman)}</span>
                <Icon icon={ArrowUpLeft} size="sm" className="text-on-surface-muted transition-transform group-hover:-translate-x-0.5 group-hover:-translate-y-0.5" />
              </span>
            </Link>
          ))}
        </div>
      ) : null}
    </section>
  )
}

export function OrderDetailPage() {
  const { isAuthenticated, isLoading } = useAuth()
  const [order, setOrder] = useState<OrderDetail | null>(null)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(true)
  const id = window.location.pathname.split('/').filter(Boolean).at(-1) ?? ''

  async function loadOrder() {
    setError('')
    setLoading(true)
    try {
      setOrder(await api<OrderDetail>(`/orders/${id}/`, { guest: false }))
    } catch (failure) {
      setError(failure instanceof ApiError && failure.status === 404 ? 'سفارش پیدا نشد.' : 'دریافت جزئیات سفارش انجام نشد.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (isLoading || !isAuthenticated) return
    let active = true
    api<OrderDetail>(`/orders/${id}/`, { guest: false })
      .then((data) => { if (active) setOrder(data) })
      .catch((failure: unknown) => { if (active) setError(failure instanceof ApiError && failure.status === 404 ? 'سفارش پیدا نشد.' : 'دریافت جزئیات سفارش انجام نشد.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [id, isAuthenticated, isLoading])

  async function cancel() {
    setBusy(true)
    setError('')
    try {
      await api(`/orders/${id}/cancel/`, { method: 'POST', guest: false, body: { reason: 'درخواست مشتری از فروشگاه' } })
      setMessage('سفارش لغو شد و رزرو موجودی آزاد شد.')
      setOrder(await api<OrderDetail>(`/orders/${id}/`, { guest: false }))
    } catch (failure) {
      setError(failure instanceof ApiError ? failure.message : 'لغو سفارش انجام نشد.')
    } finally {
      setBusy(false)
    }
  }

  async function retryPayment() {
    setBusy(true)
    setError('')
    const keyStorage = `medisa.payment-retry.${id}.idempotency`
    const key = sessionStorage.getItem(keyStorage) ?? crypto.randomUUID()
    sessionStorage.setItem(keyStorage, key)
    try {
      const result = await api<{ redirect_url?: string | null }>(`/orders/${id}/payments/retry/`, { method: 'POST', guest: false, body: {}, headers: { 'Idempotency-Key': key } })
      if (result.redirect_url) {
        sessionStorage.removeItem(keyStorage)
        window.location.assign(result.redirect_url)
        return
      }
      setMessage('نشانی پرداخت از درگاه دریافت نشد. همین تلاش را دوباره انجام دهید؛ سفارش و رزرو موجودی حفظ شده‌اند.')
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 400) {
        try {
          const refreshed = await api<OrderDetail>(`/orders/${id}/`, { guest: false })
          const currentStatus = refreshed.payments.at(-1)?.status
          if (['failed', 'rejected', 'expired', 'succeeded', 'cancelled'].includes(currentStatus ?? '')) sessionStorage.removeItem(keyStorage)
          setOrder(refreshed)
        } catch { /* Keep the original payment error visible if refresh also fails. */ }
      }
      setError(failure instanceof ApiError && failure.status === 503 ? 'درگاه آنلاین هنوز در دسترس نیست؛ سفارش و رزرو آن حفظ شده‌اند. همین تلاش را دوباره انجام دهید.' : failure instanceof ApiError ? failure.message : 'تلاش پرداخت انجام نشد.')
    } finally {
      setBusy(false)
    }
  }

  async function submitReceipt(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    const form = new FormData(event.currentTarget)
    const keyStorage = `medisa.receipt.${id}.idempotency`
    const key = sessionStorage.getItem(keyStorage) ?? crypto.randomUUID()
    sessionStorage.setItem(keyStorage, key)
    try {
      await apiForm(`/orders/${id}/card-transfer-submissions/`, form, { 'Idempotency-Key': key })
      sessionStorage.removeItem(keyStorage)
      setMessage('رسید برای بررسی ثبت شد.')
      setOrder(await api<OrderDetail>(`/orders/${id}/`, { guest: false }))
    } catch (failure) {
      setError(failure instanceof ApiError ? failure.message : 'ارسال رسید انجام نشد.')
    } finally {
      setBusy(false)
    }
  }

  if (!isLoading && !isAuthenticated) {
    return <section className="container-editorial page-shell max-w-5xl"><AccountPageHeading eyebrow="ACCOUNT / ORDER">سفارش</AccountPageHeading><Link className="link-editorial mt-gutter-md inline-flex text-on-surface" to="/login">برای مشاهده سفارش وارد شوید</Link></section>
  }

  if (loading || !order) {
    return (
      <section className="container-editorial page-shell max-w-5xl">
        <AccountPageHeading eyebrow="ACCOUNT / ORDER">جزئیات سفارش</AccountPageHeading>
        {loading ? <div role="status" className="mt-gutter-lg space-y-gutter-sm"><span className="sr-only">در حال دریافت جزئیات سفارش…</span><div className="h-28 animate-pulse rounded-sm bg-surface-container" /><div className="h-48 animate-pulse rounded-sm bg-surface-container" /></div> : (
          <div className="mt-gutter-lg rounded-sm border border-error/25 bg-error-container p-gutter-md text-error">
            <p role="alert">{error || 'دریافت جزئیات سفارش انجام نشد.'}</p>
            <Button className="mt-gutter-sm" variant="secondary" onClick={() => void loadOrder()}>تلاش دوباره</Button>
          </div>
        )}
      </section>
    )
  }

  const latestPayment = order.payments.at(-1)
  const paymentUnavailable = new URLSearchParams(window.location.search).has('paymentUnavailable')

  return (
    <section className="container-editorial page-shell max-w-5xl">
      <Breadcrumb><Link to="/">خانه</Link><span aria-hidden="true">/</span><Link to="/account">حساب کاربری</Link><span aria-hidden="true">/</span><Link to="/account/orders">سفارش‌ها</Link><span aria-hidden="true">/</span><span className="text-on-surface">سفارش {order.order_number.toLocaleString('fa-IR')}</span></Breadcrumb>
      <AccountPageHeading eyebrow="ACCOUNT / ORDER DETAIL">سفارش {order.order_number.toLocaleString('fa-IR')}</AccountPageHeading>

      {paymentUnavailable ? <p role="status" className="mt-gutter-md rounded-sm border border-outline-variant bg-surface-container p-gutter-md font-body text-body-sm text-on-surface">سفارش ثبت و موجودی آن رزرو شده است. درگاه آنلاین فعلاً در دسترس نیست؛ سفارش شما ثبت باقی مانده است.</p> : null}
      {message ? <p role="status" className="mt-gutter-sm rounded-sm bg-soft-sage-tint p-gutter-sm font-body text-body-sm text-soft-sage-deep">{message}</p> : null}
      {error ? <p role="alert" className="mt-gutter-sm rounded-sm bg-error-container p-gutter-sm font-body text-body-sm text-error">{error}</p> : null}

      <div className="mt-gutter-lg grid items-start gap-gutter-md md:grid-cols-2">
        <section aria-labelledby="order-status-title" className="rounded-sm border border-outline-variant bg-surface-white p-gutter-md sm:p-gutter-lg">
          <div className="flex items-start justify-between gap-gutter-sm border-b border-outline-variant pb-gutter-sm">
            <h2 id="order-status-title" className="font-title text-title-lg text-on-surface">وضعیت سفارش و پرداخت</h2>
            <StatusPill tone={orderStatusTone(order.status)}>{statusText[order.status] ?? order.status}</StatusPill>
          </div>
          <dl className="mt-gutter-sm grid gap-gutter-sm">
            <div className="flex items-center justify-between gap-gutter-sm"><dt className="font-body text-body-sm text-on-surface-muted">روش پرداخت</dt><dd className="font-body text-body-sm text-on-surface">{paymentMethodText[order.payment_method] ?? order.payment_method}</dd></div>
            <div className="flex items-center justify-between gap-gutter-sm"><dt className="font-body text-body-sm text-on-surface-muted">وضعیت پرداخت</dt><dd className="font-body text-body-sm text-on-surface">{latestPayment ? paymentStatusText[latestPayment.status] ?? latestPayment.status : 'ثبت نشده'}</dd></div>
            <div className="flex items-center justify-between gap-gutter-sm"><dt className="font-body text-body-sm text-on-surface-muted">مبلغ سفارش</dt><dd className="font-label text-label-md text-on-surface tabular-nums">{formatToman(order.total_toman)}</dd></div>
          </dl>
          <div className="mt-gutter-md flex flex-wrap gap-gutter-sm border-t border-outline-variant pt-gutter-sm">
            {order.payment_method === 'online' && order.status === 'placed' && latestPayment?.can_retry ? <Button size="sm" disabled={busy} isLoading={busy} onClick={() => void retryPayment()}>{['pending', 'initiated'].includes(latestPayment.status) ? 'اتصال دوباره به درگاه' : 'تلاش دوباره برای پرداخت'}</Button> : null}
            {order.status === 'placed' ? <Button size="sm" variant="secondary" disabled={busy} onClick={() => void cancel()}>لغو سفارش</Button> : null}
          </div>
        </section>

        <section aria-labelledby="delivery-address-title" className="rounded-sm border border-outline-variant bg-surface-white p-gutter-md sm:p-gutter-lg">
          <div className="flex items-center gap-gutter-sm border-b border-outline-variant pb-gutter-sm"><span className="inline-flex size-9 items-center justify-center bg-surface-container text-on-surface-muted"><Icon icon={MapPin} size="sm" /></span><h2 id="delivery-address-title" className="font-title text-title-lg text-on-surface">نشانی تحویل</h2></div>
          <p className="mt-gutter-sm font-body text-body-sm leading-7 text-on-surface-muted">{order.address.province}، {order.address.city}، {order.address.district}، {order.address.street}، پلاک {order.address.plaque}</p>
        </section>
      </div>

      <section aria-labelledby="order-items-title" className="mt-gutter-md rounded-sm border border-outline-variant bg-surface-white p-gutter-md sm:p-gutter-lg">
        <div className="flex items-center gap-gutter-sm border-b border-outline-variant pb-gutter-sm"><span className="inline-flex size-9 items-center justify-center bg-surface-container text-on-surface-muted"><Icon icon={Package} size="sm" /></span><h2 id="order-items-title" className="font-title text-title-lg text-on-surface">اقلام سفارش</h2></div>
        <div className="divide-y divide-outline-variant">
          {order.items.map((item) => (
            <div key={item.id} className="grid grid-cols-[minmax(0,1fr)_auto] gap-gutter-sm py-gutter-sm sm:grid-cols-[minmax(0,1fr)_auto_auto] sm:items-center sm:gap-gutter-lg">
              <div className="min-w-0"><p className="font-title text-title-sm text-on-surface">{item.product_name_snapshot}</p>{item.variant_name_snapshot ? <p className="mt-1 font-body text-label-sm text-on-surface-muted">{item.variant_name_snapshot}</p> : null}</div>
              <span className="font-body text-body-sm text-on-surface-muted">تعداد {item.quantity.toLocaleString('fa-IR')}</span>
              <span className="col-span-2 font-label text-label-md text-on-surface tabular-nums sm:col-span-1 sm:text-end">{formatToman(item.line_total_toman)}</span>
            </div>
          ))}
        </div>
        <div className="flex items-center justify-between gap-gutter-sm border-t border-outline-variant pt-gutter-md"><span className="font-title text-title-md text-on-surface">مبلغ کل</span><span className="font-title text-title-lg text-on-surface tabular-nums">{formatToman(order.total_toman)}</span></div>
      </section>

      {order.payment_method === 'card_to_card' && order.status === 'placed' && latestPayment && ['pending', 'failed', 'rejected'].includes(latestPayment.status) ? (
        <form onSubmit={(event) => void submitReceipt(event)} className="mt-gutter-md rounded-sm border border-outline-variant bg-surface-white p-gutter-md sm:p-gutter-lg">
          <div className="mb-gutter-md flex items-center gap-gutter-sm border-b border-outline-variant pb-gutter-sm"><span className="inline-flex size-9 items-center justify-center bg-surface-container text-on-surface-muted"><Icon icon={ReceiptText} size="sm" /></span><h2 className="font-title text-title-lg text-on-surface">ارسال رسید کارت‌به‌کارت</h2></div>
          <div className="grid gap-gutter-sm sm:grid-cols-2">
            <label className="flex flex-col gap-1.5 font-label text-label-sm text-on-surface sm:col-span-2">تصویر رسید<input required name="receipt_image" type="file" accept="image/*" className="rounded-sm border border-outline-variant bg-surface-white p-gutter-sm text-body-sm file:me-gutter-sm file:rounded-sm file:border-0 file:bg-surface-container file:px-gutter-sm file:py-1" /></label>
            <label className="flex flex-col gap-1.5 font-label text-label-sm text-on-surface">چهار رقم آخر کارت مبدأ<input required name="source_card_last_four" inputMode="numeric" pattern="[0-9]{4}" maxLength={4} className="h-11 rounded-sm border border-outline-variant px-gutter-sm" dir="ltr" /></label>
            <label className="flex flex-col gap-1.5 font-label text-label-sm text-on-surface">مبلغ انتقال (تومان)<input required name="transferred_amount_toman" type="number" min="1" defaultValue={latestPayment.amount_toman} className="h-11 rounded-sm border border-outline-variant px-gutter-sm" /></label>
            <label className="flex flex-col gap-1.5 font-label text-label-sm text-on-surface sm:col-span-2">زمان انتقال<input required name="transferred_at" type="datetime-local" className="h-11 rounded-sm border border-outline-variant px-gutter-sm sm:max-w-sm" /></label>
          </div>
          <Button type="submit" className="mt-gutter-md" isLoading={busy} disabled={busy}>ارسال برای بررسی</Button>
        </form>
      ) : null}

      {order.card_transfer_submissions.length ? (
        <section className="mt-gutter-md rounded-sm border border-outline-variant bg-surface-white p-gutter-md sm:p-gutter-lg">
          <h2 className="font-title text-title-lg text-on-surface">رسیدهای کارت‌به‌کارت</h2>
          <ul className="mt-gutter-sm divide-y divide-outline-variant">
            {order.card_transfer_submissions.map((submission) => <li key={submission.id} className="flex flex-wrap items-center justify-between gap-gutter-sm py-gutter-sm font-body text-body-sm"><span>رسید {submission.approved === null ? 'در انتظار بررسی' : submission.approved ? 'تأییدشده' : 'ردشده'}</span><span className="font-label text-label-md tabular-nums">{formatToman(submission.transferred_amount_toman)}</span></li>)}
          </ul>
        </section>
      ) : null}
    </section>
  )
}
