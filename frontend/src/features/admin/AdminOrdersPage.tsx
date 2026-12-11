import { useState } from 'react'
import { Eye } from 'lucide-react'
import { useAuth } from '@/features/auth/useAuth'
import { formatNumberFa } from '@/shared/lib/format'
import { Badge } from '@/shared/ui/Badge'
import { Button } from '@/shared/ui/Button'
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
} from './adminShared'
import { cancelOrderAsStaff, confirmCodOrder } from './adminSalesApi'
import type { AdminOrderDetail, AdminOrderEvent, AdminOrderItem, AdminOrderRow } from './adminSalesApi'
import { useAdminList, useAdminRecord } from './useAdminData'

const orderStatusLabels: Record<string, string> = {
  placed: 'ثبت‌شده',
  confirmed: 'تأییدشده',
  preparing: 'در حال آماده‌سازی',
  cancelled: 'لغوشده',
}

const paymentMethodLabels: Record<string, string> = {
  online: 'پرداخت آنلاین',
  card_to_card: 'کارت‌به‌کارت',
  cod: 'پرداخت هنگام تحویل',
}

const statusTone: Record<string, 'neutral' | 'rose' | 'sage' | 'outline'> = {
  placed: 'outline',
  confirmed: 'sage',
  preparing: 'rose',
  cancelled: 'neutral',
}

function OrderDetail({ orderId, onChanged }: { orderId: string; onChanged: () => void }) {
  const { user } = useAuth()
  const order = useAdminRecord<AdminOrderDetail>(`/admin/orders/${orderId}/`)
  const [itemPage, setItemPage] = useState(1)
  const items = useAdminList<AdminOrderItem>(`/admin/orders/${orderId}/items/`, {}, itemPage)
  const [eventPage, setEventPage] = useState(1)
  const events = useAdminList<AdminOrderEvent>(`/admin/orders/${orderId}/events/`, {}, eventPage)
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState('')
  const canCancel = hasPermission(user, 'orders.cancel_preparing_order')
  const canConfirmCod = hasPermission(user, 'orders.confirm_cod_order')

  async function run(action: () => Promise<unknown>) {
    setBusy(true)
    setActionError('')
    try {
      await action()
      order.reload()
      events.reload()
      onChanged()
    } catch (cause) {
      setActionError(adminErrorMessage(cause))
    } finally {
      setBusy(false)
    }
  }

  if (!order.data) {
    return order.error
      ? <p role="alert" className="text-body-sm text-error">{order.error}</p>
      : <p role="status" className="text-body-sm text-on-surface-muted">در حال دریافت سفارش…</p>
  }
  const data = order.data
  const isCancelled = data.status === 'cancelled'

  return (
    <div className="flex flex-col gap-gutter-lg">
      {(actionError || order.error) && <p role="alert" className="text-body-sm text-error">{actionError || order.error}</p>}

      <dl className="grid gap-gutter-md sm:grid-cols-3 text-body-sm">
        <div><dt className="text-on-surface-muted">شماره سفارش</dt><dd className="font-medium tabular-nums">{formatNumberFa(data.order_number)}</dd></div>
        <div><dt className="text-on-surface-muted">وضعیت</dt><dd><Badge variant={statusTone[data.status]}>{labelFor(orderStatusLabels, data.status)}</Badge></dd></div>
        <div><dt className="text-on-surface-muted">روش پرداخت</dt><dd>{labelFor(paymentMethodLabels, data.payment_method)}</dd></div>
        <div><dt className="text-on-surface-muted">مشتری (شناسه)</dt><dd className="tabular-nums">{formatNumberFa(data.customer_id)}</dd></div>
        <div><dt className="text-on-surface-muted">ثبت</dt><dd>{formatDateTime(data.created_at)}</dd></div>
        <div><dt className="text-on-surface-muted">مبلغ کل</dt><dd className="font-medium tabular-nums">{formatNumberFa(data.total_toman)} تومان</dd></div>
        {data.cancellation_reason && (
          <div className="sm:col-span-3"><dt className="text-on-surface-muted">دلیل لغو</dt><dd>{data.cancellation_reason}</dd></div>
        )}
      </dl>

      {(canCancel || canConfirmCod) && (
        <div className="flex flex-wrap gap-gutter-sm border-t border-outline-variant pt-gutter-md">
          {canConfirmCod && data.payment_method === 'cod' && !isCancelled && (
            <Button size="sm" isLoading={busy} onClick={() => { if (window.confirm('سفارش پرداخت هنگام تحویل تأیید شود؟')) void run(() => confirmCodOrder(data.id)) }}>
              تأیید سفارش پرداخت هنگام تحویل
            </Button>
          )}
          {canCancel && !isCancelled && (
            <Button
              size="sm"
              variant="secondary"
              disabled={busy}
              onClick={() => {
                const reason = window.prompt('دلیل لغو سفارش را وارد کنید')?.trim()
                if (!reason) return
                void run(() => cancelOrderAsStaff(data.id, reason))
              }}
            >
              لغو سفارش
            </Button>
          )}
        </div>
      )}

      <div>
        <h3 className="font-label text-title-sm">اقلام سفارش</h3>
        {items.error && <p role="alert" className="mt-2 text-body-sm text-error">{items.error}</p>}
        <div className="mt-2 overflow-x-auto">
          <table className="w-full text-right text-body-sm">
            <thead>
              <tr className="border-b border-outline-variant">
                <th className="p-2 font-medium">محصول</th>
                <th className="p-2 font-medium">SKU</th>
                <th className="p-2 font-medium">تعداد</th>
                <th className="p-2 font-medium">قیمت واحد</th>
                <th className="p-2 font-medium">جمع قلم</th>
              </tr>
            </thead>
            <tbody>
              {items.loading ? (
                <tr><td colSpan={5} className="p-4 text-center text-on-surface-muted">در حال دریافت…</td></tr>
              ) : items.error ? (
                <tr><td colSpan={5} className="p-4 text-center text-error">دریافت اقلام ممکن نشد.</td></tr>
              ) : items.rows.length === 0 ? (
                <tr><td colSpan={5} className="p-4 text-center text-on-surface-muted">قلمی برای این سفارش ثبت نشده است.</td></tr>
              ) : items.rows.map((item) => (
                <tr key={item.id} className="border-b border-outline-variant">
                  <td className="p-2">
                    {item.product_name_snapshot}
                    {item.variant_name_snapshot && <span className="text-on-surface-muted"> — {item.variant_name_snapshot}</span>}
                  </td>
                  <td dir="ltr" className="p-2">{item.sku_snapshot}</td>
                  <td className="p-2 tabular-nums">{formatNumberFa(item.quantity)}</td>
                  <td className="p-2 tabular-nums">{formatNumberFa(item.unit_price_toman)}</td>
                  <td className="p-2 tabular-nums">{formatNumberFa(item.line_total_toman)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <AdminPagination page={itemPage} hasNext={items.hasNext} count={items.count} disabled={items.loading} onPageChange={setItemPage} />
      </div>

      <div>
        <h3 className="font-label text-title-sm">رویدادهای سفارش</h3>
        {events.error && <p role="alert" className="mt-2 text-body-sm text-error">{events.error}</p>}
        {events.loading && <p role="status" className="mt-2 text-body-sm text-on-surface-muted">در حال دریافت رویدادها…</p>}
        <ul className="mt-2 flex flex-col gap-2 text-body-sm">
          {events.rows.length === 0 && !events.loading && !events.error && <li className="text-on-surface-muted">رویدادی ثبت نشده است.</li>}
          {events.rows.map((event) => (
            <li key={event.id} className="border border-outline-variant p-2">
              <span className="font-medium">{event.event_type}</span>
              <span className="ms-2 text-on-surface-muted">{formatDateTime(event.created_at)}</span>
              {event.reason && <div className="text-on-surface-muted">{event.reason}</div>}
            </li>
          ))}
        </ul>
        <div className="mt-2">
          <AdminPagination page={eventPage} hasNext={events.hasNext} count={events.count} disabled={events.loading} onPageChange={setEventPage} />
        </div>
      </div>
    </div>
  )
}

export function AdminOrdersPage() {
  const [status, setStatus] = useState('')
  const [paymentMethod, setPaymentMethod] = useState('')
  const [orderNumber, setOrderNumber] = useState('')
  const [page, setPage] = useState(1)
  const orders = useAdminList<AdminOrderRow>(
    '/admin/orders/',
    { status: status || undefined, payment_method: paymentMethod || undefined, search: orderNumber.trim() || undefined },
    page,
  )
  const [selectedId, setSelectedId] = useState<string | null>(null)

  function resetPage<T>(setter: (value: T) => void) {
    return (value: T) => {
      setter(value)
      setPage(1)
    }
  }

  return (
    <section dir="rtl" className="flex flex-col gap-gutter-lg">
      <AdminPageHeader
        eyebrow="فروش"
        title="سفارش‌ها"
        description="فهرست سفارش‌ها، جزئیات، اقلام و رویدادها"
      />

      {orders.error && <p role="alert" className="border border-error/40 bg-error/5 p-4 text-body-sm text-error">{orders.error}</p>}

      <div className="admin-card grid gap-3 sm:grid-cols-3">
        <select className={adminFieldClass} value={status} onChange={(event) => resetPage(setStatus)(event.target.value)} aria-label="فیلتر وضعیت سفارش">
          <option value="">همه وضعیت‌ها</option>
          {Object.entries(orderStatusLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select>
        <select className={adminFieldClass} value={paymentMethod} onChange={(event) => resetPage(setPaymentMethod)(event.target.value)} aria-label="فیلتر روش پرداخت">
          <option value="">همه روش‌های پرداخت</option>
          {Object.entries(paymentMethodLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select>
        <input
          className={adminFieldClass}
          dir="ltr"
          inputMode="numeric"
          value={orderNumber}
          onChange={(event) => resetPage(setOrderNumber)(event.target.value)}
          placeholder="شماره سفارش"
          aria-label="جستجوی شماره سفارش"
        />
      </div>

      <div className={adminTableCardClass}>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[760px] text-right text-body-sm">
            <thead className="bg-surface-container text-on-surface-muted">
              <tr>
                <th className={adminThClass}>شماره</th>
                <th className={adminThClass}>روش پرداخت</th>
                <th className={adminThClass}>وضعیت</th>
                <th className={adminThClass}>مبلغ کل</th>
                <th className={adminThClass}>ثبت</th>
                <th className={adminThClass}>عملیات</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant">
              {orders.loading ? (
                <tr><td colSpan={6} className="px-5 py-10 text-center text-on-surface-muted">در حال دریافت سفارش‌ها…</td></tr>
              ) : orders.error ? (
                <tr><td colSpan={6} className="px-5 py-10 text-center text-error">دریافت سفارش‌ها ممکن نشد.</td></tr>
              ) : orders.rows.length === 0 ? (
                <tr><td colSpan={6} className="px-5 py-10 text-center text-on-surface-muted">سفارشی پیدا نشد.</td></tr>
              ) : orders.rows.map((row) => (
                <tr key={row.id} className="transition-colors hover:bg-surface-container/60">
                  <td className={`${adminTdClass} font-medium tabular-nums`}>{formatNumberFa(row.order_number)}</td>
                  <td className={adminTdClass}>{labelFor(paymentMethodLabels, row.payment_method)}</td>
                  <td className={adminTdClass}><Badge variant={statusTone[row.status]}>{labelFor(orderStatusLabels, row.status)}</Badge></td>
                  <td className={`${adminTdClass} tabular-nums`}>{formatNumberFa(row.total_toman)} تومان</td>
                  <td className={`${adminTdClass} whitespace-nowrap`}>{formatDateTime(row.created_at)}</td>
                  <td className={adminTdClass}>
                    <Button size="sm" variant="ghost" leadingIcon={<Eye size={14} />} onClick={() => setSelectedId(row.id)}>جزئیات</Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <AdminPagination page={page} hasNext={orders.hasNext} count={orders.count} disabled={orders.loading} onPageChange={setPage} />
      </div>

      <Modal open={selectedId !== null} onClose={() => setSelectedId(null)} title="جزئیات سفارش" size="lg">
        {selectedId && <OrderDetail orderId={selectedId} onChanged={() => orders.reload()} />}
      </Modal>
    </section>
  )
}
