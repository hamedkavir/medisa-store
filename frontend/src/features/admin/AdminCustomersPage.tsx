import { useState } from 'react'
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
  adminFieldClass,
  adminTableCardClass,
  adminTdClass,
  adminThClass,
  formatDateTime,
  hasPermission,
  labelFor,
} from './adminShared'

const orderStatusLabels: Record<string, string> = {
  placed: 'ثبت‌شده',
  confirmed: 'تأییدشده',
  preparing: 'در حال آماده‌سازی',
  cancelled: 'لغوشده',
}
import type { AdminCustomerAddress, AdminCustomerDetail, AdminCustomerRow, AdminOrderRow } from './adminSalesApi'
import { useAdminList, useAdminRecord } from './useAdminData'

function CustomerAddresses({ customerId, reason }: { customerId: number; reason: string }) {
  const [page, setPage] = useState(1)
  const addresses = useAdminList<AdminCustomerAddress>(`/admin/customers/${customerId}/addresses/`, { reason }, page)

  return (
    <div className="flex flex-col gap-gutter-sm">
      {addresses.error && <p role="alert" className="text-body-sm text-error">{addresses.error}</p>}
      {addresses.loading ? (
        <p role="status" className="text-body-sm text-on-surface-muted">در حال دریافت آدرس‌ها…</p>
      ) : addresses.error ? null : addresses.rows.length === 0 ? (
        <p className="text-body-sm text-on-surface-muted">آدرسی ثبت نشده است.</p>
      ) : addresses.rows.map((address) => (
        <div key={address.id} className="border border-outline-variant p-3 text-body-sm">
          <div className="font-medium">
            {address.title}
            {address.is_default && <Badge className="ms-2" variant="sage">پیش‌فرض</Badge>}
          </div>
          <p className="mt-1">
            {address.recipient_first_name} {address.recipient_last_name} · <span dir="ltr">{address.recipient_phone}</span>
          </p>
          <p className="mt-1 text-on-surface-muted">
            {address.province_name}، {address.city_name}، {address.district}، {address.street}
            {address.plaque && `، پلاک ${address.plaque}`}
            {address.unit && `، واحد ${address.unit}`}
          </p>
          <p dir="ltr" className="mt-1 text-right text-on-surface-muted">{address.postal_code}</p>
        </div>
      ))}
      <AdminPagination page={page} hasNext={addresses.hasNext} count={addresses.count} disabled={addresses.loading} onPageChange={setPage} />
    </div>
  )
}

function CustomerOrders({ customerId }: { customerId: number }) {
  const [page, setPage] = useState(1)
  const orders = useAdminList<AdminOrderRow>(`/admin/customers/${customerId}/orders/`, {}, page)

  return (
    <div className="flex flex-col gap-gutter-sm">
      {orders.error && <p role="alert" className="text-body-sm text-error">{orders.error}</p>}
      <div className="overflow-x-auto">
        <table className="w-full text-right text-body-sm">
          <thead>
            <tr className="border-b border-outline-variant">
              <th className="p-2 font-medium">شماره سفارش</th>
              <th className="p-2 font-medium">وضعیت</th>
              <th className="p-2 font-medium">مبلغ کل</th>
              <th className="p-2 font-medium">ثبت</th>
            </tr>
          </thead>
          <tbody>
            {orders.loading ? (
              <tr><td colSpan={4} className="p-4 text-center text-on-surface-muted">در حال دریافت…</td></tr>
            ) : orders.error ? (
              <tr><td colSpan={4} className="p-4 text-center text-error">دریافت سفارش‌ها ممکن نشد.</td></tr>
            ) : orders.rows.length === 0 ? (
              <tr><td colSpan={4} className="p-4 text-center text-on-surface-muted">سفارشی ثبت نشده است.</td></tr>
            ) : orders.rows.map((row) => (
              <tr key={row.id} className="border-b border-outline-variant">
                <td className="p-2 tabular-nums">{formatNumberFa(row.order_number)}</td>
                <td className="p-2">{labelFor(orderStatusLabels, row.status)}</td>
                <td className="p-2 tabular-nums">{formatNumberFa(row.total_toman)} تومان</td>
                <td className="p-2">{formatDateTime(row.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <AdminPagination page={page} hasNext={orders.hasNext} count={orders.count} disabled={orders.loading} onPageChange={setPage} />
    </div>
  )
}

function CustomerDetail({ customerId }: { customerId: number }) {
  const { user } = useAuth()
  const canSensitive = hasPermission(user, 'accounts.view_sensitive_customer_data')
  const canAddresses = canSensitive && hasPermission(user, 'addresses.view_customeraddress')
  const [reasonDraft, setReasonDraft] = useState('')
  const [sensitiveReason, setSensitiveReason] = useState<string | null>(null)
  const [addressReason, setAddressReason] = useState<string | null>(null)
  const [revealError, setRevealError] = useState('')

  const path = sensitiveReason
    ? `/admin/customers/${customerId}/?include_sensitive=true&reason=${encodeURIComponent(sensitiveReason)}`
    : `/admin/customers/${customerId}/`
  const customer = useAdminRecord<AdminCustomerDetail>(path)
  const data = customer.data

  function reasonOrError(): string | null {
    const reason = reasonDraft.trim()
    if (!reason) {
      setRevealError('برای مشاهده اطلاعات حساس، دلیل دسترسی را وارد کنید.')
      return null
    }
    setRevealError('')
    return reason
  }

  if (!data) {
    return customer.error
      ? <p role="alert" className="text-body-sm text-error">{customer.error}</p>
      : <p role="status" className="text-body-sm text-on-surface-muted">در حال دریافت اطلاعات مشتری…</p>
  }

  return (
    <div className="flex flex-col gap-gutter-lg">
      {(customer.error || revealError) && <p role="alert" className="text-body-sm text-error">{revealError || customer.error}</p>}

      <dl className="grid gap-gutter-md sm:grid-cols-2 text-body-sm">
        <div><dt className="text-on-surface-muted">نام</dt><dd>{[data.first_name, data.last_name].filter(Boolean).join(' ') || '—'}</dd></div>
        <div><dt className="text-on-surface-muted">وضعیت حساب</dt><dd><Badge variant={data.is_active ? 'sage' : 'outline'}>{data.is_active ? 'فعال' : 'غیرفعال'}</Badge></dd></div>
        <div><dt className="text-on-surface-muted">عضویت</dt><dd>{formatDateTime(data.date_joined)}</dd></div>
        <div><dt className="text-on-surface-muted">آخرین ورود</dt><dd>{formatDateTime(data.last_login)}</dd></div>
        <div><dt className="text-on-surface-muted">تأیید شماره موبایل</dt><dd>{formatDateTime(data.phone_verified_at)}</dd></div>
        <div>
          <dt className="text-on-surface-muted">شماره موبایل</dt>
          <dd dir="ltr" className="text-right">{data.phone_number ?? 'پنهان'}</dd>
        </div>
      </dl>

      {canSensitive && (
        <div className="flex flex-col gap-gutter-sm border-t border-outline-variant pt-gutter-md">
          <p className="text-body-xs text-on-surface-muted">
            دسترسی به اطلاعات حساس ثبت می‌شود. دلیل دسترسی را وارد کنید.
          </p>
          <Input label="دلیل دسترسی" maxLength={255} value={reasonDraft} onChange={(event) => setReasonDraft(event.target.value)} />
          <div className="flex flex-wrap gap-gutter-sm">
            {data.phone_number === undefined && (
              <Button size="sm" variant="secondary" disabled={customer.loading} onClick={() => { const reason = reasonOrError(); if (reason) setSensitiveReason(reason) }}>
                {customer.loading && sensitiveReason ? 'در حال دریافت شماره موبایل…' : 'نمایش شماره موبایل'}
              </Button>
            )}
            {canAddresses && (
              <Button size="sm" variant="secondary" onClick={() => { const reason = reasonOrError(); if (reason) setAddressReason(reason) }}>
                نمایش آدرس‌ها
              </Button>
            )}
          </div>
        </div>
      )}

      {addressReason && (
        <div className="border-t border-outline-variant pt-gutter-md">
          <h3 className="font-label text-title-sm">آدرس‌های مشتری</h3>
          <div className="mt-2">
            <CustomerAddresses customerId={customerId} reason={addressReason} />
          </div>
        </div>
      )}

      <div className="border-t border-outline-variant pt-gutter-md">
        <h3 className="font-label text-title-sm">سفارش‌های مشتری</h3>
        <div className="mt-2">
          <CustomerOrders customerId={customerId} />
        </div>
      </div>
    </div>
  )
}

export function AdminCustomersPage() {
  const [search, setSearch] = useState('')
  const [active, setActive] = useState('')
  const [page, setPage] = useState(1)
  const customers = useAdminList<AdminCustomerRow>(
    '/admin/customers/',
    { search: search.trim() || undefined, is_active: active || undefined },
    page,
  )
  const [selectedId, setSelectedId] = useState<number | null>(null)

  return (
    <section dir="rtl" className="flex flex-col gap-gutter-lg">
      <AdminPageHeader eyebrow="مشتریان" title="مدیریت مشتریان" description="فهرست مشتریان و جزئیات حساب، آدرس و سفارش‌ها" />

      {customers.error && <p role="alert" className="border border-error/40 bg-error/5 p-4 text-body-sm text-error">{customers.error}</p>}

      <div className="admin-card flex flex-col gap-3 sm:flex-row">
        <input
          className={`${adminFieldClass} sm:flex-1`}
          value={search}
          onChange={(event) => {
            setSearch(event.target.value)
            setPage(1)
          }}
          placeholder="جستجوی نام مشتری"
          aria-label="جستجوی مشتری"
        />
        <select
          className={`${adminFieldClass} sm:w-48`}
          value={active}
          onChange={(event) => {
            setActive(event.target.value)
            setPage(1)
          }}
          aria-label="فیلتر وضعیت مشتری"
        >
          <option value="">همه</option>
          <option value="true">فعال</option>
          <option value="false">غیرفعال</option>
        </select>
      </div>

      <div className={adminTableCardClass}>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-right text-body-sm">
            <thead className="bg-surface-container text-on-surface-muted">
              <tr>
                <th className={adminThClass}>نام</th>
                <th className={adminThClass}>وضعیت</th>
                <th className={adminThClass}>تأیید موبایل</th>
                <th className={adminThClass}>عضویت</th>
                <th className={adminThClass}>عملیات</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant">
              {customers.loading ? (
                <tr><td colSpan={5} className="px-5 py-10 text-center text-on-surface-muted">در حال دریافت مشتریان…</td></tr>
              ) : customers.error ? (
                <tr><td colSpan={5} className="px-5 py-10 text-center text-error">دریافت مشتریان ممکن نشد.</td></tr>
              ) : customers.rows.length === 0 ? (
                <tr><td colSpan={5} className="px-5 py-10 text-center text-on-surface-muted">مشتری‌ای پیدا نشد.</td></tr>
              ) : customers.rows.map((row) => (
                <tr key={row.id} className="transition-colors hover:bg-surface-container/60">
                  <td className={`${adminTdClass} font-medium`}>{[row.first_name, row.last_name].filter(Boolean).join(' ') || '—'}</td>
                  <td className={adminTdClass}><Badge variant={row.is_active ? 'sage' : 'outline'}>{row.is_active ? 'فعال' : 'غیرفعال'}</Badge></td>
                  <td className={`${adminTdClass} whitespace-nowrap`}>{row.phone_verified_at ? 'تأیید شده' : '—'}</td>
                  <td className={`${adminTdClass} whitespace-nowrap`}>{formatDateTime(row.date_joined)}</td>
                  <td className={adminTdClass}>
                    <Button size="sm" variant="ghost" leadingIcon={<Eye size={14} />} onClick={() => setSelectedId(row.id)}>جزئیات</Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <AdminPagination page={page} hasNext={customers.hasNext} count={customers.count} disabled={customers.loading} onPageChange={setPage} />
      </div>

      <Modal open={selectedId !== null} onClose={() => setSelectedId(null)} title="جزئیات مشتری" size="lg">
        {selectedId !== null && <CustomerDetail key={selectedId} customerId={selectedId} />}
      </Modal>
    </section>
  )
}
