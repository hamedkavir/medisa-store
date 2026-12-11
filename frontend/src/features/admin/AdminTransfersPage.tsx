import { useState } from 'react'
import type { FormEvent } from 'react'
import { Eye, Plus, RefreshCw } from 'lucide-react'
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
  adminTextAreaClass,
  adminThClass,
  formatDateTime,
  hasPermission,
  labelFor,
  newIdempotencyKey,
} from './adminShared'
import {
  addTransferLine,
  closeTransferShortage,
  createTransfer,
  dispatchTransfer,
  listAllWarehouses,
  receiveTransfer,
  removeTransferLine,
  updateTransferLine,
  updateTransferNotes,
} from './adminInventoryApi'
import type { AdminTransfer, AdminTransferLine, AdminWarehouse, StockCondition, TransferStatus } from './adminInventoryApi'
import { VariantSelect } from './AdminStockOperations'
import { stockConditionLabels } from './adminStockLabels'
import { useAdminList, useAdminRecord, useLoadedList } from './useAdminData'

const transferStatusLabels: Record<string, string> = {
  draft: 'پیش‌نویس',
  dispatched: 'ارسال‌شده',
  partially_received: 'دریافت جزئی',
  received: 'دریافت کامل',
  closed_shortage: 'بسته‌شده با کسری',
}

const statusTone: Record<TransferStatus, 'neutral' | 'rose' | 'sage' | 'outline'> = {
  draft: 'outline',
  dispatched: 'rose',
  partially_received: 'rose',
  received: 'sage',
  closed_shortage: 'neutral',
}

type TransferPermissions = {
  change: boolean
  dispatch: boolean
  receive: boolean
  closeShortage: boolean
}

function TransferCreateForm({ warehouses, onSaved }: { warehouses: AdminWarehouse[]; onSaved: () => void }) {
  const [code, setCode] = useState('')
  const [source, setSource] = useState('')
  const [destination, setDestination] = useState('')
  const [notes, setNotes] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await createTransfer({
        code: code.trim(),
        source_warehouse: source,
        destination_warehouse: destination,
        notes: notes.trim(),
      })
      onSaved()
    } catch (cause) {
      setError(adminErrorMessage(cause))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="flex flex-col gap-gutter-md" onSubmit={(event) => void submit(event)}>
      {error && <p role="alert" className="text-body-sm text-error">{error}</p>}
      <div className="grid gap-gutter-md sm:grid-cols-2">
        <Input label="کد سند" required dir="ltr" maxLength={32} value={code} onChange={(event) => setCode(event.target.value)} />
        <span />
        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md">انبار مبدأ</span>
          <select required className={adminFieldClass} value={source} onChange={(event) => setSource(event.target.value)}>
            <option value="">انتخاب انبار</option>
            {warehouses.map((warehouse) => <option key={warehouse.id} value={warehouse.id}>{warehouse.name}</option>)}
          </select>
        </label>
        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md">انبار مقصد</span>
          <select required className={adminFieldClass} value={destination} onChange={(event) => setDestination(event.target.value)}>
            <option value="">انتخاب انبار</option>
            {warehouses.map((warehouse) => <option key={warehouse.id} value={warehouse.id}>{warehouse.name}</option>)}
          </select>
        </label>
      </div>
      <label className="flex flex-col gap-gutter-xs">
        <span className="font-label text-label-md">یادداشت</span>
        <textarea className={adminTextAreaClass} value={notes} onChange={(event) => setNotes(event.target.value)} />
      </label>
      <div className="flex justify-end gap-gutter-sm border-t border-outline-variant pt-gutter-md">
        <Button type="submit" isLoading={busy} disabled={!source || !destination || source === destination}>ایجاد سند</Button>
      </div>
    </form>
  )
}

function TransferNotesForm({ initial, busy, onSave }: { initial: string; busy: boolean; onSave: (notes: string) => void }) {
  const [notes, setNotes] = useState(initial)
  return (
    <form
      className="flex flex-col gap-gutter-sm"
      onSubmit={(event) => {
        event.preventDefault()
        onSave(notes.trim())
      }}
    >
      <label className="flex flex-col gap-gutter-xs">
        <span className="font-label text-label-md">یادداشت سند</span>
        <textarea className={adminTextAreaClass} value={notes} onChange={(event) => setNotes(event.target.value)} />
      </label>
      <div>
        <Button type="submit" size="sm" variant="secondary" isLoading={busy}>ذخیره یادداشت</Button>
      </div>
    </form>
  )
}

function AddLineForm({ onAdd, busy }: { onAdd: (variant: string, quantity: number) => Promise<boolean>; busy: boolean }) {
  const [variant, setVariant] = useState('')
  const [quantity, setQuantity] = useState('')
  return (
    <form
      className="grid gap-gutter-sm sm:grid-cols-3"
      onSubmit={async (event) => {
        event.preventDefault()
        if (await onAdd(variant, Number(quantity))) {
          setVariant('')
          setQuantity('')
        }
      }}
    >
      <div className="sm:col-span-2">
        <VariantSelect value={variant} onChange={setVariant} />
      </div>
      <Input label="تعداد" required type="number" min="1" step={1} inputMode="numeric" value={quantity} onChange={(event) => setQuantity(event.target.value)} />
      <div className="sm:col-span-3">
        <Button type="submit" size="sm" isLoading={busy} disabled={!variant}>افزودن قلم</Button>
      </div>
    </form>
  )
}

function ReceiveForm({
  lines,
  busy,
  onReceive,
}: {
  lines: AdminTransferLine[]
  busy: boolean
  onReceive: (payload: { idempotency_key: string; notes: string; lines: { transfer_line_id: string; stock_condition: StockCondition; quantity_received: number }[] }) => Promise<boolean>
}) {
  const pending = lines.filter((line) => line.remaining_quantity > 0)
  const [rows, setRows] = useState<Record<string, { quantity: string; condition: StockCondition }>>({})
  const [notes, setNotes] = useState('')
  const [idempotencyKey, setIdempotencyKey] = useState(newIdempotencyKey)

  const quantityOf = (id: string) => Number(rows[id]?.quantity || 0)
  const overLine = pending.find((line) => quantityOf(line.id) > line.remaining_quantity)
  const selected = pending.filter((line) => quantityOf(line.id) > 0)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (selected.length === 0 || overLine) return
    const ok = await onReceive({
      idempotency_key: idempotencyKey,
      notes: notes.trim(),
      lines: selected.map((line) => ({
        transfer_line_id: line.id,
        stock_condition: rows[line.id]?.condition ?? 'sellable',
        quantity_received: quantityOf(line.id),
      })),
    })
    if (ok) {
      setRows({})
      setNotes('')
      setIdempotencyKey(newIdempotencyKey())
    }
  }

  return (
    <form className="flex flex-col gap-gutter-md border-t border-outline-variant pt-gutter-md" onSubmit={(event) => void submit(event)}>
      <h3 className="font-label text-title-sm">ثبت دریافت کالا</h3>
      {overLine && (
        <p role="alert" className="text-body-sm text-error">
          تعداد دریافتی «{overLine.sku}» بیشتر از مانده مجاز است.
        </p>
      )}
      <div className="overflow-x-auto">
        <table className="w-full text-right text-body-sm">
          <thead>
            <tr className="border-b border-outline-variant">
              <th className="p-2 font-medium">SKU</th>
              <th className="p-2 font-medium">مانده</th>
              <th className="p-2 font-medium">تعداد دریافتی</th>
              <th className="p-2 font-medium">وضعیت کالا</th>
            </tr>
          </thead>
          <tbody>
            {pending.map((line) => (
              <tr key={line.id} className="border-b border-outline-variant">
                <td dir="ltr" className="p-2">{line.sku}</td>
                <td className="p-2 tabular-nums">{formatNumberFa(line.remaining_quantity)}</td>
                <td className="p-2">
                  <input
                    type="number"
                    min="0"
                    max={line.remaining_quantity}
                    step={1}
                    inputMode="numeric"
                    className={adminFieldClass}
                    value={rows[line.id]?.quantity ?? ''}
                    onChange={(event) => setRows({ ...rows, [line.id]: { quantity: event.target.value, condition: rows[line.id]?.condition ?? 'sellable' } })}
                    aria-label={`تعداد دریافتی ${line.sku}`}
                  />
                </td>
                <td className="p-2">
                  <select
                    className={adminFieldClass}
                    value={rows[line.id]?.condition ?? 'sellable'}
                    onChange={(event) => setRows({ ...rows, [line.id]: { quantity: rows[line.id]?.quantity ?? '', condition: event.target.value as StockCondition } })}
                    aria-label={`وضعیت کالای ${line.sku}`}
                  >
                    {Object.entries(stockConditionLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
                  </select>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <label className="flex flex-col gap-gutter-xs">
        <span className="font-label text-label-md">یادداشت دریافت</span>
        <textarea className={adminTextAreaClass} value={notes} onChange={(event) => setNotes(event.target.value)} />
      </label>
      <div>
        <Button type="submit" size="sm" isLoading={busy} disabled={selected.length === 0 || overLine !== undefined}>ثبت دریافت</Button>
      </div>
    </form>
  )
}

function TransferDetail({
  transferId,
  permissions,
  onChanged,
}: {
  transferId: string
  permissions: TransferPermissions
  onChanged: () => void
}) {
  const transfer = useAdminRecord<AdminTransfer>(`/admin/inventory/transfers/${transferId}/`)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const data = transfer.data

  async function run(action: () => Promise<unknown>): Promise<boolean> {
    setBusy(true)
    setError('')
    try {
      await action()
      transfer.reload()
      onChanged()
      return true
    } catch (cause) {
      setError(adminErrorMessage(cause))
      return false
    } finally {
      setBusy(false)
    }
  }

  if (!data) {
    return transfer.error
      ? <p role="alert" className="text-body-sm text-error">{transfer.error}</p>
      : <p role="status" className="text-body-sm text-on-surface-muted">در حال دریافت سند…</p>
  }

  const isDraft = data.status === 'draft'
  const inTransit = data.status === 'dispatched' || data.status === 'partially_received'

  return (
    <div className="flex flex-col gap-gutter-lg">
      {(error || transfer.error) && <p role="alert" className="text-body-sm text-error">{error || transfer.error}</p>}

      <dl className="grid gap-gutter-md sm:grid-cols-2 text-body-sm">
        <div><dt className="text-on-surface-muted">کد سند</dt><dd dir="ltr" className="font-medium">{data.code}</dd></div>
        <div><dt className="text-on-surface-muted">وضعیت</dt><dd><Badge variant={statusTone[data.status]}>{labelFor(transferStatusLabels, data.status)}</Badge></dd></div>
        <div><dt className="text-on-surface-muted">مبدأ</dt><dd>{data.source_warehouse_name}</dd></div>
        <div><dt className="text-on-surface-muted">مقصد</dt><dd>{data.destination_warehouse_name}</dd></div>
        <div><dt className="text-on-surface-muted">ایجاد</dt><dd>{formatDateTime(data.created_at)}</dd></div>
        <div><dt className="text-on-surface-muted">ارسال</dt><dd>{formatDateTime(data.dispatched_at)}</dd></div>
      </dl>

      <div className="overflow-x-auto">
        <table className="w-full text-right text-body-sm">
          <thead>
            <tr className="border-b border-outline-variant">
              <th className="p-2 font-medium">SKU</th>
              <th className="p-2 font-medium">محصول</th>
              <th className="p-2 font-medium">تعداد</th>
              <th className="p-2 font-medium">ارسال‌شده</th>
              <th className="p-2 font-medium">دریافت‌شده</th>
              <th className="p-2 font-medium">کسری</th>
              <th className="p-2 font-medium">مانده</th>
              {isDraft && permissions.change && <th className="p-2 font-medium">عملیات</th>}
            </tr>
          </thead>
          <tbody>
            {data.lines.length === 0 ? (
              <tr><td colSpan={8} className="p-4 text-center text-on-surface-muted">قلمی ثبت نشده است.</td></tr>
            ) : data.lines.map((line) => (
              <tr key={line.id} className="border-b border-outline-variant">
                <td dir="ltr" className="p-2">{line.sku}</td>
                <td className="p-2">{line.product_name}</td>
                <td className="p-2 tabular-nums">{formatNumberFa(line.quantity)}</td>
                <td className="p-2 tabular-nums">{formatNumberFa(line.dispatched_quantity)}</td>
                <td className="p-2 tabular-nums">{formatNumberFa(line.received_quantity)}</td>
                <td className="p-2 tabular-nums">{formatNumberFa(line.shortage_quantity)}</td>
                <td className="p-2 tabular-nums">{formatNumberFa(line.remaining_quantity)}</td>
                {isDraft && permissions.change && (
                  <td className="p-2">
                    <div className="flex gap-1 whitespace-nowrap">
                      <Button
                        size="sm"
                        variant="ghost"
                        disabled={busy}
                        onClick={() => {
                          const next = window.prompt('تعداد جدید را وارد کنید', String(line.quantity))
                          if (next === null) return
                          const value = Number(next)
                          if (!Number.isInteger(value) || value < 1) {
                            setError('تعداد باید عدد صحیح و بزرگ‌تر از صفر باشد.')
                            return
                          }
                          void run(() => updateTransferLine(data.id, line.id, value))
                        }}
                      >
                        ویرایش
                      </Button>
                      <Button size="sm" variant="ghost" disabled={busy} onClick={() => { if (window.confirm('این قلم حذف شود؟')) void run(() => removeTransferLine(data.id, line.id)) }}>
                        حذف
                      </Button>
                    </div>
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {isDraft && permissions.change && (
        <div className="flex flex-col gap-gutter-md border-t border-outline-variant pt-gutter-md">
          <h3 className="font-label text-title-sm">افزودن قلم</h3>
          <AddLineForm busy={busy} onAdd={(variant, quantity) => run(() => addTransferLine(data.id, { product_variant: variant, quantity }))} />
          <TransferNotesForm key={data.updated_at} initial={data.notes} busy={busy} onSave={(notes) => void run(() => updateTransferNotes(data.id, notes))} />
        </div>
      )}

      {isDraft && permissions.dispatch && (
        <div>
          <Button
            isLoading={busy}
            onClick={() => {
              if (window.confirm('سند ارسال شود؟ پس از ارسال، قلم‌ها قابل ویرایش نیستند.')) void run(() => dispatchTransfer(data.id))
            }}
          >
            ارسال سند
          </Button>
        </div>
      )}

      {inTransit && permissions.receive && (
        <ReceiveForm lines={data.lines} busy={busy} onReceive={(payload) => run(() => receiveTransfer(data.id, payload))} />
      )}

      {inTransit && permissions.closeShortage && (
        <div>
          <Button
            variant="secondary"
            disabled={busy}
            onClick={() => {
              if (window.confirm('کسری این سند بسته شود؟ این عمل برگشت‌پذیر نیست.')) void run(() => closeTransferShortage(data.id))
            }}
          >
            بستن سند با کسری
          </Button>
        </div>
      )}

      <div className="border-t border-outline-variant pt-gutter-md">
        <h3 className="font-label text-title-sm">رسیدها</h3>
        {data.receipts.length === 0 ? (
          <p className="mt-2 text-body-sm text-on-surface-muted">هنوز رسیدی ثبت نشده است.</p>
        ) : (
          <ul className="mt-2 flex flex-col gap-2 text-body-sm">
            {data.receipts.map((receipt) => (
              <li key={receipt.id} className="border border-outline-variant p-3">
                <div className="font-medium">{formatDateTime(receipt.received_at)}</div>
                <ul className="mt-1 text-on-surface-muted">
                  {receipt.lines.map((line, index) => (
                    <li key={`${receipt.id}-${index}`}>
                      <span dir="ltr">{line.sku}</span> · {labelFor(stockConditionLabels, line.stock_condition)} · {formatNumberFa(line.quantity_received)}
                    </li>
                  ))}
                </ul>
                {receipt.notes && <p className="mt-1">{receipt.notes}</p>}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}

export function AdminTransfersPage() {
  const { user } = useAuth()
  const warehouses = useLoadedList(listAllWarehouses)
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const transfers = useAdminList<AdminTransfer>('/admin/inventory/transfers/', { status: status || undefined }, page)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [createOpen, setCreateOpen] = useState(false)
  const [notice, setNotice] = useState('')

  const permissions: TransferPermissions = {
    change: hasPermission(user, 'inventory.change_warehousetransfer'),
    dispatch: hasPermission(user, 'inventory.dispatch_warehousetransfer'),
    receive: hasPermission(user, 'inventory.receive_warehousetransfer'),
    closeShortage: hasPermission(user, 'inventory.close_warehousetransfer_shortage'),
  }
  const canCreate = hasPermission(user, 'inventory.add_warehousetransfer')
  const activeWarehouses = warehouses.items.filter((warehouse) => warehouse.is_active)

  return (
    <section dir="rtl" className="flex flex-col gap-gutter-lg">
      <AdminPageHeader
        eyebrow="انبار و موجودی"
        title="گردش کالا"
        description="سندهای انتقال کالا بین انبارها: ایجاد، ارسال، دریافت و بستن کسری"
        actions={
          <>
            <Button variant="secondary" leadingIcon={<RefreshCw size={16} />} onClick={() => transfers.reload()} disabled={transfers.loading}>
              به‌روزرسانی
            </Button>
            {canCreate && <Button leadingIcon={<Plus size={16} />} onClick={() => setCreateOpen(true)} disabled={warehouses.loading || !!warehouses.error || activeWarehouses.length < 2}>سند جدید</Button>}
          </>
        }
      />

      {notice && <p role="status" className="border border-soft-sage/40 bg-soft-sage-tint p-4 text-body-sm text-soft-sage-deep">{notice}</p>}
      {warehouses.loading && <p role="status" className="text-body-sm text-on-surface-muted">در حال دریافت انبارها…</p>}
      {warehouses.error && <p role="alert" className="border border-error/40 bg-error/5 p-4 text-body-sm text-error">{warehouses.error}</p>}
      {transfers.error && <p role="alert" className="border border-error/40 bg-error/5 p-4 text-body-sm text-error">{transfers.error}</p>}

      <div className="admin-card">
        <select
          className={`${adminFieldClass} sm:w-64`}
          value={status}
          onChange={(event) => {
            setStatus(event.target.value)
            setPage(1)
          }}
          aria-label="فیلتر وضعیت سند"
        >
          <option value="">همه وضعیت‌ها</option>
          {Object.entries(transferStatusLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select>
      </div>

      <div className={adminTableCardClass}>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-right text-body-sm">
            <thead className="bg-surface-container text-on-surface-muted">
              <tr>
                <th className={adminThClass}>کد سند</th>
                <th className={adminThClass}>مبدأ</th>
                <th className={adminThClass}>مقصد</th>
                <th className={adminThClass}>وضعیت</th>
                <th className={adminThClass}>ایجاد</th>
                <th className={adminThClass}>عملیات</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant">
              {transfers.loading ? (
                <tr><td colSpan={6} className="px-5 py-10 text-center text-on-surface-muted">در حال دریافت اسناد…</td></tr>
              ) : transfers.error ? (
                <tr><td colSpan={6} className="px-5 py-10 text-center text-error">دریافت اسناد ممکن نشد.</td></tr>
              ) : transfers.rows.length === 0 ? (
                <tr><td colSpan={6} className="px-5 py-10 text-center text-on-surface-muted">سندی پیدا نشد.</td></tr>
              ) : transfers.rows.map((row) => (
                <tr key={row.id} className="transition-colors hover:bg-surface-container/60">
                  <td dir="ltr" className={`${adminTdClass} font-medium`}>{row.code}</td>
                  <td className={adminTdClass}>{row.source_warehouse_name}</td>
                  <td className={adminTdClass}>{row.destination_warehouse_name}</td>
                  <td className={adminTdClass}><Badge variant={statusTone[row.status]}>{labelFor(transferStatusLabels, row.status)}</Badge></td>
                  <td className={`${adminTdClass} whitespace-nowrap`}>{formatDateTime(row.created_at)}</td>
                  <td className={adminTdClass}>
                    <Button size="sm" variant="ghost" leadingIcon={<Eye size={14} />} onClick={() => setSelectedId(row.id)}>جزئیات</Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <AdminPagination page={page} hasNext={transfers.hasNext} count={transfers.count} disabled={transfers.loading} onPageChange={setPage} />
      </div>

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="سند انتقال جدید" size="lg">
        {createOpen && (warehouses.loading
          ? <p role="status" className="text-body-sm text-on-surface-muted">در حال دریافت انبارها…</p>
          : warehouses.error
            ? <p role="alert" className="text-body-sm text-error">{warehouses.error}</p>
            : activeWarehouses.length < 2
              ? <p className="text-body-sm text-on-surface-muted">برای انتقال، دست‌کم دو انبار فعال لازم است.</p>
              : <TransferCreateForm
            warehouses={activeWarehouses}
            onSaved={() => {
              setCreateOpen(false)
              setNotice('سند انتقال ایجاد شد. برای افزودن قلم، جزئیات سند را باز کنید.')
              transfers.reload()
            }}
          />
        )}
      </Modal>

      <Modal open={selectedId !== null} onClose={() => setSelectedId(null)} title="جزئیات سند انتقال" size="lg">
        {selectedId && (
          <TransferDetail
            transferId={selectedId}
            permissions={permissions}
            onChanged={() => transfers.reload()}
          />
        )}
      </Modal>
    </section>
  )
}
