import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { api, apiForm, apiList, ApiError } from '@/shared/lib/api'
import { formatToman } from '@/shared/lib/format'
import { useAuth } from '@/features/auth/useAuth'

type Order = { id: string; order_number: number; status: string; payment_method: string; total_toman: number; created_at: string }
const statusText: Record<string, string> = { placed: 'ثبت‌شده', confirmed: 'تأییدشده', preparing: 'در حال آماده‌سازی', cancelled: 'لغوشده' }
const paymentStatusText: Record<string, string> = { pending: 'در انتظار پرداخت', initiated: 'ارجاع به درگاه', pending_review: 'در انتظار بررسی رسید', succeeded: 'پرداخت‌شده', failed: 'ناموفق', rejected: 'ردشده', expired: 'منقضی', cancelled: 'لغوشده' }
const paymentMethodText: Record<string, string> = { online: 'پرداخت آنلاین', card_to_card: 'کارت‌به‌کارت', cod: 'پرداخت هنگام تحویل' }

export function OrdersPage() {
  const { isAuthenticated, isLoading } = useAuth()
  const [orders, setOrders] = useState<Order[]>([])
  const [state, setState] = useState<'loading' | 'success' | 'error'>('loading')
  useEffect(() => { if (isLoading || !isAuthenticated) return; let active = true; apiList<Order>('/orders/').then((data) => { if (active) { setOrders(data); setState('success') } }).catch(() => { if (active) setState('error') }); return () => { active = false } }, [isAuthenticated, isLoading])
  if (!isLoading && !isAuthenticated) return <section className="mx-auto max-w-5xl px-page-margin-mobile py-section"><h1 className="font-headline text-headline-lg">سفارش‌های من</h1><Link to="/login" className="mt-gutter-md inline-block text-dusty-pink-deep underline">برای مشاهده سفارش‌ها وارد شوید</Link></section>
  return <section className="mx-auto max-w-5xl px-page-margin-mobile py-section lg:px-page-margin"><h1 className="font-headline text-headline-lg">سفارش‌های من</h1>{state === 'loading' ? <p className="mt-gutter-lg">در حال دریافت سفارش‌ها…</p> : null}{state === 'error' ? <p role="alert" className="mt-gutter-lg">دریافت سفارش‌ها انجام نشد. صفحه را دوباره بارگذاری کنید.</p> : null}{state === 'success' && orders.length === 0 ? <div className="mt-gutter-lg border border-outline-variant p-gutter-lg">هنوز سفارشی ثبت نشده است. <Link to="/catalog" className="text-dusty-pink-deep underline">مرور کاتالوگ</Link></div> : null}<div className="mt-gutter-lg flex flex-col gap-gutter-sm">{orders.map((order) => <Link key={order.id} to={`/account/orders/${order.id}`} className="flex flex-wrap items-center justify-between gap-gutter-sm border border-outline-variant bg-surface-white p-gutter-md hover:border-primary"><span>سفارش {order.order_number} · {statusText[order.status] ?? order.status}</span><span>{formatToman(order.total_toman)}</span><time dateTime={order.created_at}>{new Date(order.created_at).toLocaleDateString('fa-IR')}</time></Link>)}</div></section>
}

export function OrderDetailPage() {
  const { isAuthenticated, isLoading } = useAuth()
  const [order, setOrder] = useState<(Order & { items: { id: string; product_name_snapshot: string; sku_snapshot: string; variant_name_snapshot: string; quantity: number; unit_price_toman: number; line_total_toman: number }[]; address: { province: string; city: string; district: string; street: string; plaque: string }; payments: { id: string; status: string; attempt_number: number; amount_toman: number; can_retry: boolean }[]; card_transfer_submissions: { id: string; approved: boolean | null; transferred_amount_toman: number; created_at: string }[] }) | null>(null)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const id = window.location.pathname.split('/').filter(Boolean).at(-1) ?? ''
  useEffect(() => { if (isLoading || !isAuthenticated) return; let active = true; api<typeof order>(`/orders/${id}/`, { guest: false }).then((data) => { if (active) setOrder(data) }).catch((failure: unknown) => { if (active) setError(failure instanceof ApiError && failure.status === 404 ? 'سفارش پیدا نشد.' : 'دریافت جزئیات سفارش انجام نشد.') }); return () => { active = false } }, [id, isAuthenticated, isLoading])
  async function cancel() { setBusy(true); setError(''); try { await api(`/orders/${id}/cancel/`, { method: 'POST', guest: false, body: { reason: 'درخواست مشتری از فروشگاه' } }); setMessage('سفارش لغو شد و رزرو موجودی آزاد شد.'); setOrder(await api<NonNullable<typeof order>>(`/orders/${id}/`, { guest: false })) } catch (failure) { setError(failure instanceof ApiError ? failure.message : 'لغو سفارش انجام نشد.') } finally { setBusy(false) } }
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
          const refreshed = await api<NonNullable<typeof order>>(`/orders/${id}/`, { guest: false })
          const currentStatus = refreshed.payments.at(-1)?.status
          if (['failed', 'rejected', 'expired', 'succeeded', 'cancelled'].includes(currentStatus ?? '')) {
            sessionStorage.removeItem(keyStorage)
          }
          setOrder(refreshed)
        } catch { /* Keep the original payment error visible if refresh also fails. */ }
      }
      setError(failure instanceof ApiError && failure.status === 503 ? 'درگاه آنلاین هنوز در دسترس نیست؛ سفارش و رزرو آن حفظ شده‌اند. همین تلاش را دوباره انجام دهید.' : failure instanceof ApiError ? failure.message : 'تلاش پرداخت انجام نشد.')
    } finally { setBusy(false) }
  }
  async function submitReceipt(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError('')
    const form = new FormData(event.currentTarget)
    const keyStorage = `medisa.receipt.${id}.idempotency`
    const key = sessionStorage.getItem(keyStorage) ?? crypto.randomUUID()
    sessionStorage.setItem(keyStorage, key)
    try { await apiForm(`/orders/${id}/card-transfer-submissions/`, form, { 'Idempotency-Key': key }); sessionStorage.removeItem(keyStorage); setMessage('رسید برای بررسی ثبت شد.'); setOrder(await api<typeof order>(`/orders/${id}/`, { guest: false })) }
    catch (failure) { setError(failure instanceof ApiError ? failure.message : 'ارسال رسید انجام نشد.') }
    finally { setBusy(false) }
  }
  if (!isLoading && !isAuthenticated) return <section className="mx-auto max-w-5xl px-page-margin-mobile py-section"><Link to="/login">برای مشاهده سفارش وارد شوید</Link></section>
  if (!order) return <section className="mx-auto max-w-5xl px-page-margin-mobile py-section">{error || 'در حال دریافت جزئیات سفارش…'}</section>
  const latestPayment = order.payments.at(-1)
  return <section className="mx-auto max-w-5xl px-page-margin-mobile py-section lg:px-page-margin"><Link to="/account/orders" className="text-label-md text-dusty-pink-deep underline">بازگشت به سفارش‌ها</Link><h1 className="mt-gutter-md font-headline text-headline-lg">سفارش {order.order_number}</h1>{new URLSearchParams(window.location.search).has('paymentUnavailable') ? <p className="mt-gutter-md border border-outline-variant bg-surface-container p-gutter-md">سفارش ثبت و موجودی آن رزرو شده است. درگاه آنلاین فعلاً در دسترس نیست؛ سفارش شما ثبت باقی مانده است.</p> : null}{message ? <p role="status" className="mt-gutter-sm text-soft-sage-deep">{message}</p> : null}{error ? <p role="alert" className="mt-gutter-sm text-error">{error}</p> : null}<div className="mt-gutter-lg grid gap-gutter-lg md:grid-cols-2"><section className="border border-outline-variant p-gutter-md"><h2 className="font-title text-title-lg">وضعیت سفارش و پرداخت</h2><p className="mt-gutter-sm">وضعیت سفارش: {statusText[order.status] ?? order.status}</p><p>روش پرداخت: {paymentMethodText[order.payment_method] ?? order.payment_method}</p><p>وضعیت پرداخت: {latestPayment ? paymentStatusText[latestPayment.status] ?? latestPayment.status : 'ثبت نشده'}</p>{order.payment_method === 'online' && order.status === 'placed' && latestPayment?.can_retry ? <button disabled={busy} onClick={() => void retryPayment()} className="mt-gutter-sm underline">{['pending','initiated'].includes(latestPayment.status) ? 'اتصال دوباره به درگاه پرداخت' : 'تلاش دوباره برای پرداخت'}</button> : null}{order.status === 'placed' ? <button disabled={busy} onClick={() => void cancel()} className="ms-gutter-md mt-gutter-sm text-error underline">لغو سفارش</button> : null}</section><section className="border border-outline-variant p-gutter-md"><h2 className="font-title text-title-lg">نشانی تحویل</h2><p className="mt-gutter-sm">{order.address.province}، {order.address.city}، {order.address.district}، {order.address.street}، پلاک {order.address.plaque}</p></section></div><section className="mt-gutter-lg border border-outline-variant p-gutter-md"><h2 className="font-title text-title-lg">اقلام سفارش</h2>{order.items.map((item) => <div key={item.id} className="flex justify-between gap-gutter-md border-b border-outline-variant py-gutter-sm"><span>{item.product_name_snapshot} {item.variant_name_snapshot} × {item.quantity}</span><span>{formatToman(item.line_total_toman)}</span></div>)}<p className="mt-gutter-md text-end font-title text-title-lg">مبلغ کل: {formatToman(order.total_toman)}</p></section>{order.payment_method === 'card_to_card' && order.status === 'placed' && latestPayment && ['pending','failed','rejected'].includes(latestPayment.status) ? <form onSubmit={(event) => void submitReceipt(event)} className="mt-gutter-md flex flex-col gap-gutter-sm border border-outline-variant p-gutter-md"><h2 className="font-title text-title-lg">ارسال رسید کارت‌به‌کارت</h2><label>تصویر رسید<input required name="receipt_image" type="file" accept="image/*" /></label><label>چهار رقم آخر کارت مبدأ<input required name="source_card_last_four" inputMode="numeric" pattern="[0-9]{4}" maxLength={4} className="ms-gutter-sm border p-1" /></label><label>مبلغ انتقال (تومان)<input required name="transferred_amount_toman" type="number" min="1" defaultValue={latestPayment.amount_toman} className="ms-gutter-sm border p-1" /></label><label>زمان انتقال<input required name="transferred_at" type="datetime-local" className="ms-gutter-sm border p-1" /></label><button disabled={busy} className="rounded-sm bg-primary px-gutter-md py-gutter-sm text-on-primary">ارسال برای بررسی</button></form> : null}{order.card_transfer_submissions.length ? <section className="mt-gutter-md border border-outline-variant p-gutter-md"><h2 className="font-title text-title-lg">رسیدهای کارت‌به‌کارت</h2>{order.card_transfer_submissions.map((item) => <p key={item.id}>رسید {item.approved === null ? 'در انتظار بررسی' : item.approved ? 'تأییدشده' : 'ردشده'} · {formatToman(item.transferred_amount_toman)}</p>)}</section> : null}</section>
}
