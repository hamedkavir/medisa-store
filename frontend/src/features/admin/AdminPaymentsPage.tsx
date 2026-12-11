import { useState } from 'react'
import type { FormEvent } from 'react'
import { Eye } from 'lucide-react'
import { useAuth } from '@/features/auth/useAuth'
import { formatNumberFa } from '@/shared/lib/format'
import { Badge } from '@/shared/ui/Badge'
import { Button } from '@/shared/ui/Button'
import { Input } from '@/shared/ui/Input'
import { Modal } from '@/shared/ui/Modal'
import { AdminPageHeader } from './components/AdminPageHeader'
import { AdminPagination } from './components/AdminPagination'
import {
  adminErrorMessage,
  adminFieldClass,
  adminTableCardClass,
  adminTdClass,
  adminThClass,
  formatDateTime,
  hasPermission,
  labelFor,
  newIdempotencyKey,
} from './adminShared'
import { recordCodCollection, resolveAmbiguousPayment } from './adminSalesApi'
import type { AdminOrderStatus, AdminPaymentEvent, AdminPaymentMethod, AdminPaymentRow, AdminPaymentStatus } from './adminSalesApi'
import { useAdminList, useAdminRecord } from './useAdminData'

const paymentStatusLabels: Record<AdminPaymentStatus, string> = {
  pending: 'در انتظار پرداخت',
  initiating: 'در حال اتصال به درگاه',
  initiation_unknown: 'نتیجه اتصال نامشخص',
  initiated: 'ارجاع به درگاه',
  pending_review: 'در انتظار بررسی',
  succeeded: 'پرداخت‌شده',
  failed: 'ناموفق',
  rejected: 'ردشده',
  expired: 'منقضی',
  cancelled: 'لغوشده',
}

const orderStatusLabels: Record<AdminOrderStatus, string> = {
  placed: 'ثبت‌شده',
  confirmed: 'تأییدشده',
  preparing: 'در حال آماده‌سازی',
  cancelled: 'لغوشده',
}

const paymentMethodLabels: Record<AdminPaymentMethod, string> = {
  online: 'پرداخت آنلاین',
  card_to_card: 'کارت‌به‌کارت',
  cod: 'پرداخت هنگام تحویل',
}

const statusTone: Record<AdminPaymentStatus, 'neutral' | 'rose' | 'sage' | 'outline'> = {
  pending: 'outline',
  initiating: 'outline',
  initiation_unknown: 'rose',
  initiated: 'outline',
  pending_review: 'rose',
  succeeded: 'sage',
  failed: 'neutral',
  rejected: 'neutral',
  expired: 'neutral',
  cancelled: 'neutral',
}

function ResolveAmbiguousForm({ paymentId, onDone }: { paymentId: string; onDone: () => void }) {
  const [reason, setReason] = useState('')
  const [evidence, setEvidence] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await resolveAmbiguousPayment(paymentId, { reason: reason.trim(), evidence_reference: evidence.trim() })
      onDone()
    } catch (cause) {
      setError(adminErrorMessage(cause))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="grid gap-gutter-sm border-t border-outline-variant pt-gutter-md sm:grid-cols-2" onSubmit={(event) => void submit(event)}>
      <h3 className="font-label text-title-sm sm:col-span-2">تطبیق پرداخت نامشخص</h3>
      <p className="text-body-xs text-on-surface-muted sm:col-span-2">
        فقط پس از بررسی خارج از سامانه و تأیید عدم تراکنش، ثبت کنید. شناسه مستند بررسی الزامی است.
      </p>
      {error && <p role="alert" className="text-body-sm text-error sm:col-span-2">{error}</p>}
      <Input label="دلیل" required maxLength={255} value={reason} onChange={(event) => setReason(event.target.value)} />
      <Input label="شناسه مستند" required maxLength={160} dir="ltr" value={evidence} onChange={(event) => setEvidence(event.target.value)} />
      <div className="sm:col-span-2">
        <Button type="submit" size="sm" isLoading={busy}>ثبت تطبیق</Button>
      </div>
    </form>
  )
}

function CodCollectionForm({ paymentId, onDone }: { paymentId: string; onDone: () => void }) {
  const [amount, setAmount] = useState('')
  const [collectedAt, setCollectedAt] = useState('')
  const [idempotencyKey, setIdempotencyKey] = useState(newIdempotencyKey)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await recordCodCollection(
        paymentId,
        { amount_toman: Number(amount), collected_at: new Date(collectedAt).toISOString() },
        idempotencyKey,
      )
      setAmount('')
      setCollectedAt('')
      setIdempotencyKey(newIdempotencyKey())
      onDone()
    } catch (cause) {
      setError(adminErrorMessage(cause))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="grid gap-gutter-sm border-t border-outline-variant pt-gutter-md sm:grid-cols-2" onSubmit={(event) => void submit(event)}>
      <h3 className="font-label text-title-sm sm:col-span-2">ثبت دریافت وجه هنگام تحویل</h3>
      {error && <p role="alert" className="text-body-sm text-error sm:col-span-2">{error}</p>}
      <Input label="مبلغ دریافتی (تومان)" required type="number" min="1" step={1} inputMode="numeric" value={amount} onChange={(event) => setAmount(event.target.value)} />
      <Input label="زمان دریافت" required type="datetime-local" value={collectedAt} onChange={(event) => setCollectedAt(event.target.value)} />
      <div className="sm:col-span-2">
        <Button type="submit" size="sm" isLoading={busy}>ثبت دریافت</Button>
      </div>
    </form>
  )
}

function PaymentDetail({ paymentId }: { paymentId: string }) {
  const { user } = useAuth()
  const payment = useAdminRecord<AdminPaymentRow>(`/admin/payments/${paymentId}/`)
  const [eventPage, setEventPage] = useState(1)
  const events = useAdminList<AdminPaymentEvent>(`/admin/payments/${paymentId}/events/`, {}, eventPage)
  const canReconcile = hasPermission(user, 'payments.reconcile_ambiguous_payment')
  const canCollect = hasPermission(user, 'payments.record_cod_collection')

  if (!payment.data) {
    return payment.error
      ? <p role="alert" className="text-body-sm text-error">{payment.error}</p>
      : <p role="status" className="text-body-sm text-on-surface-muted">در حال دریافت پرداخت…</p>
  }
  const data = payment.data

  return (
    <div className="flex flex-col gap-gutter-lg">
      {payment.error && <p role="alert" className="text-body-sm text-error">{payment.error}</p>}

      <dl className="grid gap-gutter-md sm:grid-cols-3 text-body-sm">
        <div><dt className="text-on-surface-muted">شماره سفارش</dt><dd className="tabular-nums">{formatNumberFa(data.order_number)}</dd></div>
        <div><dt className="text-on-surface-muted">روش پرداخت</dt><dd>{labelFor(paymentMethodLabels, data.payment_method)}</dd></div>
        <div><dt className="text-on-surface-muted">وضعیت سفارش</dt><dd>{labelFor(orderStatusLabels, data.order_status)}</dd></div>
        <div><dt className="text-on-surface-muted">تلاش</dt><dd className="tabular-nums">{formatNumberFa(data.attempt_number)}</dd></div>
        <div><dt className="text-on-surface-muted">وضعیت</dt><dd><Badge variant={statusTone[data.status]}>{labelFor(paymentStatusLabels, data.status)}</Badge></dd></div>
        <div><dt className="text-on-surface-muted">مبلغ</dt><dd className="tabular-nums">{formatNumberFa(data.amount_toman)} تومان</dd></div>
        <div><dt className="text-on-surface-muted">تأیید</dt><dd>{formatDateTime(data.verified_at)}</dd></div>
        <div><dt className="text-on-surface-muted">ایجاد</dt><dd>{formatDateTime(data.created_at)}</dd></div>
      </dl>

      <div>
        <h3 className="font-label text-title-sm">رویدادهای پرداخت</h3>
        {events.error && <p role="alert" className="mt-2 text-body-sm text-error">{events.error}</p>}
        {events.loading && <p role="status" className="mt-2 text-body-sm text-on-surface-muted">در حال دریافت رویدادها…</p>}
        <ul className="mt-2 flex flex-col gap-2 text-body-sm">
          {events.rows.length === 0 && !events.loading && !events.error && <li className="text-on-surface-muted">رویدادی ثبت نشده است.</li>}
          {events.rows.map((event) => (
            <li key={event.id} className="border border-outline-variant p-2">
              <span className="font-medium">{event.event_type}</span>
              {event.outcome && <span className="ms-2 text-on-surface-muted">{event.outcome}</span>}
              <span className="ms-2 text-on-surface-muted">{formatDateTime(event.created_at)}</span>
              {event.reason && <div className="text-on-surface-muted">{event.reason}</div>}
            </li>
          ))}
        </ul>
        <AdminPagination page={eventPage} hasNext={events.hasNext} count={events.count} disabled={events.loading} onPageChange={setEventPage} />
      </div>

      {canReconcile && data.status === 'initiation_unknown' && (
        <ResolveAmbiguousForm paymentId={data.id} onDone={() => { payment.reload(); events.reload() }} />
      )}

      {canCollect && data.payment_method === 'cod' && data.status !== 'succeeded'
        && (data.order_status === 'confirmed' || data.order_status === 'preparing') && (
          <CodCollectionForm paymentId={data.id} onDone={() => { payment.reload(); events.reload() }} />
        )}
      {canCollect && data.payment_method === 'cod' && data.status !== 'succeeded'
        && data.order_status === 'placed' && (
          <p role="status" className="border border-outline-variant p-3 text-body-sm text-on-surface-muted">
            ثبت وجه پس از تأیید سفارش یا آغاز آماده‌سازی امکان‌پذیر است.
          </p>
        )}
    </div>
  )
}

export function AdminPaymentsPage() {
  const [status, setStatus] = useState('')
  const [orderNumber, setOrderNumber] = useState('')
  const [page, setPage] = useState(1)
  const payments = useAdminList<AdminPaymentRow>(
    '/admin/payments/',
    { status: status || undefined, order_number: orderNumber.trim() || undefined },
    page,
  )
  const [selectedId, setSelectedId] = useState<string | null>(null)

  return (
    <section dir="rtl" className="flex flex-col gap-gutter-lg">
      <AdminPageHeader eyebrow="فروش" title="پرداخت‌ها" description="فهرست پرداخت‌ها، رویدادها و تطبیق پرداخت‌های نامشخص" />

      {payments.error && <p role="alert" className="border border-error/40 bg-error/5 p-4 text-body-sm text-error">{payments.error}</p>}

      <div className="admin-card grid gap-3 sm:grid-cols-2">
        <select
          className={adminFieldClass}
          value={status}
          onChange={(event) => {
            setStatus(event.target.value)
            setPage(1)
          }}
          aria-label="فیلتر وضعیت پرداخت"
        >
          <option value="">همه وضعیت‌ها</option>
          {Object.entries(paymentStatusLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select>
        <Input
          label="شماره سفارش"
          dir="ltr"
          inputMode="numeric"
          value={orderNumber}
          onChange={(event) => {
            setOrderNumber(event.target.value)
            setPage(1)
          }}
        />
      </div>

      <div className={adminTableCardClass}>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-right text-body-sm">
            <thead className="bg-surface-container text-on-surface-muted">
              <tr>
                <th className={adminThClass}>سفارش</th>
                <th className={adminThClass}>تلاش</th>
                <th className={adminThClass}>مبلغ</th>
                <th className={adminThClass}>وضعیت</th>
                <th className={adminThClass}>ایجاد</th>
                <th className={adminThClass}>عملیات</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant">
              {payments.loading ? (
                <tr><td colSpan={6} className="px-5 py-10 text-center text-on-surface-muted">در حال دریافت پرداخت‌ها…</td></tr>
              ) : payments.error ? (
                <tr><td colSpan={6} className="px-5 py-10 text-center text-error">دریافت پرداخت‌ها ممکن نشد.</td></tr>
              ) : payments.rows.length === 0 ? (
                <tr><td colSpan={6} className="px-5 py-10 text-center text-on-surface-muted">پرداختی پیدا نشد.</td></tr>
              ) : payments.rows.map((row) => (
                <tr key={row.id} className="transition-colors hover:bg-surface-container/60">
                  <td className={`${adminTdClass} tabular-nums`}>{formatNumberFa(row.order_number)}</td>
                  <td className={`${adminTdClass} tabular-nums`}>{formatNumberFa(row.attempt_number)}</td>
                  <td className={`${adminTdClass} tabular-nums`}>{formatNumberFa(row.amount_toman)} تومان</td>
                  <td className={adminTdClass}><Badge variant={statusTone[row.status]}>{labelFor(paymentStatusLabels, row.status)}</Badge></td>
                  <td className={`${adminTdClass} whitespace-nowrap`}>{formatDateTime(row.created_at)}</td>
                  <td className={adminTdClass}>
                    <Button size="sm" variant="ghost" leadingIcon={<Eye size={14} />} onClick={() => setSelectedId(row.id)}>جزئیات</Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <AdminPagination page={page} hasNext={payments.hasNext} count={payments.count} disabled={payments.loading} onPageChange={setPage} />
      </div>

      <Modal open={selectedId !== null} onClose={() => setSelectedId(null)} title="جزئیات پرداخت" size="lg">
        {selectedId && <PaymentDetail paymentId={selectedId} />}
      </Modal>
    </section>
  )
}
