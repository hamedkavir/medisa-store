import { useState } from 'react'
import type { FormEvent } from 'react'
import { Pencil, Plus, RefreshCw } from 'lucide-react'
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
} from './adminShared'
import { createWarehouse, listAllWarehouses, updateWarehouse } from './adminInventoryApi'
import type { AdminBalance, AdminStockMovement, AdminWarehouse, AdminWarehousePayload } from './adminInventoryApi'
import { ChangeConditionForm, RecordMovementForm } from './AdminStockOperations'
import { movementTypeLabels, stockConditionLabels } from './adminStockLabels'
import { useAdminList, useLoadedList } from './useAdminData'

type WarehouseDraft = { code: string; name: string; active: boolean; isDefault: boolean }

const emptyWarehouseDraft: WarehouseDraft = { code: '', name: '', active: true, isDefault: false }

export function AdminInventoryPage() {
  const { user } = useAuth()
  const warehouses = useLoadedList(listAllWarehouses)
  const [warehouseFilter, setWarehouseFilter] = useState('')
  const [balanceSearch, setBalanceSearch] = useState('')
  const [balancePage, setBalancePage] = useState(1)
  const balances = useAdminList<AdminBalance>(
    '/admin/inventory/balances/',
    { warehouse: warehouseFilter || undefined, search: balanceSearch.trim() || undefined },
    balancePage,
  )
  const [movementType, setMovementType] = useState('')
  const [movementPage, setMovementPage] = useState(1)
  const movements = useAdminList<AdminStockMovement>(
    '/admin/inventory/movements/',
    { warehouse: warehouseFilter || undefined, movement_type: movementType || undefined },
    movementPage,
  )
  const [notice, setNotice] = useState('')
  const [warehouseEditing, setWarehouseEditing] = useState<AdminWarehouse | null>(null)
  const [warehouseOpen, setWarehouseOpen] = useState(false)
  const [warehouseDraft, setWarehouseDraft] = useState<WarehouseDraft>(emptyWarehouseDraft)
  const [warehouseBusy, setWarehouseBusy] = useState(false)
  const [warehouseError, setWarehouseError] = useState('')
  const [recordOpen, setRecordOpen] = useState(false)
  const [conditionOpen, setConditionOpen] = useState(false)

  const canAddWarehouse = hasPermission(user, 'inventory.add_warehouse')
  const canChangeWarehouse = hasPermission(user, 'inventory.change_warehouse')
  const canRecord = hasPermission(user, 'inventory.record_stock_movement')
  const canChangeCondition = hasPermission(user, 'inventory.change_stock_condition')

  function openWarehouseCreate() {
    setWarehouseEditing(null)
    setWarehouseDraft(emptyWarehouseDraft)
    setWarehouseError('')
    setWarehouseOpen(true)
  }

  function openWarehouseEdit(row: AdminWarehouse) {
    setWarehouseEditing(row)
    setWarehouseDraft({ code: row.code, name: row.name, active: row.is_active, isDefault: row.is_default })
    setWarehouseError('')
    setWarehouseOpen(true)
  }

  async function saveWarehouse(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setWarehouseBusy(true)
    setWarehouseError('')
    const payload: AdminWarehousePayload = {
      code: warehouseDraft.code.trim(),
      name: warehouseDraft.name.trim(),
      is_active: warehouseDraft.active,
      is_default: warehouseDraft.isDefault,
    }
    try {
      if (warehouseEditing) await updateWarehouse(warehouseEditing.id, payload)
      else await createWarehouse(payload)
      setWarehouseOpen(false)
      warehouses.reload()
    } catch (cause) {
      setWarehouseError(adminErrorMessage(cause))
    } finally {
      setWarehouseBusy(false)
    }
  }

  function stockChanged() {
    setRecordOpen(false)
    setConditionOpen(false)
    setNotice('حرکت موجودی ثبت شد.')
    balances.reload()
    movements.reload()
  }

  const activeWarehouses = warehouses.items.filter((item) => item.is_active)
  const warehouseName = (id: string) => warehouses.items.find((item) => item.id === id)?.name ?? '—'

  return (
    <section dir="rtl" className="flex flex-col gap-gutter-lg">
      <AdminPageHeader
        eyebrow="انبار و موجودی"
        title="انبارها و موجودی"
        description="انبارها، موجودی هر مدل و ثبت حرکت‌های کالا"
        actions={
          <>
            {canAddWarehouse && (
              <Button variant="secondary" leadingIcon={<Plus size={16} />} onClick={openWarehouseCreate}>
                افزودن انبار
              </Button>
            )}
            {canRecord && <Button onClick={() => setRecordOpen(true)} disabled={warehouses.loading || !!warehouses.error || !warehouses.items.some((item) => item.is_active)}>ثبت حرکت کالا</Button>}
            {canChangeCondition && <Button variant="secondary" onClick={() => setConditionOpen(true)} disabled={warehouses.loading || !!warehouses.error || !warehouses.items.some((item) => item.is_active)}>تغییر وضعیت کالا</Button>}
          </>
        }
      />

      {notice && (
        <p role="status" className="border border-soft-sage/40 bg-soft-sage-tint p-4 text-body-sm text-soft-sage-deep">
          {notice}
        </p>
      )}

      {warehouses.error && (
        <p role="alert" className="border border-error/40 bg-error/5 p-4 text-body-sm text-error">{warehouses.error}</p>
      )}

      <div className={adminTableCardClass}>
        <div className="flex items-center justify-between border-b border-outline-variant px-5 py-4">
          <h2 className="admin-card-title">انبارها</h2>
          <span className="text-body-xs text-on-surface-muted">{formatNumberFa(warehouses.items.length)} انبار</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[520px] text-right text-body-sm">
            <thead className="bg-surface-container text-on-surface-muted">
              <tr>
                <th className={adminThClass}>کد</th>
                <th className={adminThClass}>نام</th>
                <th className={adminThClass}>وضعیت</th>
                <th className={adminThClass}>عملیات</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant">
              {warehouses.loading ? (
                <tr><td colSpan={4} className="px-5 py-10 text-center text-on-surface-muted">در حال دریافت انبارها…</td></tr>
              ) : warehouses.error ? (
                <tr><td colSpan={4} className="px-5 py-10 text-center text-error">دریافت انبارها ممکن نشد.</td></tr>
              ) : warehouses.items.length === 0 ? (
                <tr>
                  <td colSpan={4} className="px-5 py-10 text-center text-on-surface-muted">انباری ثبت نشده است.</td>
                </tr>
              ) : (
                warehouses.items.map((row) => (
                  <tr key={row.id}>
                    <td dir="ltr" className={adminTdClass}>{row.code}</td>
                    <td className={`${adminTdClass} font-medium`}>{row.name}</td>
                    <td className={adminTdClass}>
                      <div className="flex flex-wrap gap-1">
                        <Badge variant={row.is_active ? 'sage' : 'outline'}>{row.is_active ? 'فعال' : 'غیرفعال'}</Badge>
                        {row.is_default && <Badge variant="rose">پیش‌فرض</Badge>}
                      </div>
                    </td>
                    <td className={adminTdClass}>
                      {canChangeWarehouse && (
                        <Button size="sm" variant="ghost" leadingIcon={<Pencil size={14} />} onClick={() => openWarehouseEdit(row)}>
                          ویرایش
                        </Button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <div className="admin-card flex flex-col gap-3 sm:flex-row">
        <select
          className={`${adminFieldClass} sm:w-56`}
          value={warehouseFilter}
          onChange={(event) => {
            setWarehouseFilter(event.target.value)
            setBalancePage(1)
            setMovementPage(1)
          }}
          aria-label="فیلتر انبار"
        >
          <option value="">همه انبارها</option>
          {warehouses.items.map((warehouse) => (
            <option key={warehouse.id} value={warehouse.id}>{warehouse.name}</option>
          ))}
        </select>
        <input
          className={`${adminFieldClass} sm:flex-1`}
          value={balanceSearch}
          onChange={(event) => {
            setBalanceSearch(event.target.value)
            setBalancePage(1)
          }}
          placeholder="جستجوی نام محصول یا SKU"
          aria-label="جستجوی موجودی"
        />
        <Button variant="secondary" leadingIcon={<RefreshCw size={16} />} onClick={() => { warehouses.reload(); balances.reload(); movements.reload() }} disabled={warehouses.loading || balances.loading || movements.loading}>
          به‌روزرسانی
        </Button>
      </div>

      <div className={adminTableCardClass}>
        <div className="border-b border-outline-variant px-5 py-4">
          <h2 className="admin-card-title">موجودی مدل‌ها</h2>
        </div>
        {balances.error && <p role="alert" className="p-4 text-body-sm text-error">{balances.error}</p>}
        <div className="overflow-x-auto">
          <table className="w-full min-w-[820px] text-right text-body-sm">
            <thead className="bg-surface-container text-on-surface-muted">
              <tr>
                <th className={adminThClass}>انبار</th>
                <th className={adminThClass}>محصول / SKU</th>
                <th className={adminThClass}>قابل فروش</th>
                <th className={adminThClass}>قرنطینه</th>
                <th className={adminThClass}>آسیب‌دیده</th>
                <th className={adminThClass}>رزرو</th>
                <th className={adminThClass}>در دسترس</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant">
              {balances.loading ? (
                <tr><td colSpan={7} className="px-5 py-10 text-center text-on-surface-muted">در حال دریافت موجودی…</td></tr>
              ) : balances.error ? (
                <tr><td colSpan={7} className="px-5 py-10 text-center text-error">دریافت موجودی ممکن نشد.</td></tr>
              ) : balances.rows.length === 0 ? (
                <tr><td colSpan={7} className="px-5 py-10 text-center text-on-surface-muted">موجودی‌ای پیدا نشد.</td></tr>
              ) : (
                balances.rows.map((row) => (
                  <tr key={row.id}>
                    <td className={adminTdClass}>{row.warehouse_name}</td>
                    <td className={adminTdClass}>
                      <div className="font-medium">{row.product_name}</div>
                      <div dir="ltr" className="text-body-xs text-on-surface-muted">{row.sku}</div>
                    </td>
                    <td className={`${adminTdClass} tabular-nums`}>{formatNumberFa(row.sellable_quantity)}</td>
                    <td className={`${adminTdClass} tabular-nums`}>{formatNumberFa(row.quarantine_quantity)}</td>
                    <td className={`${adminTdClass} tabular-nums`}>{formatNumberFa(row.damaged_quantity)}</td>
                    <td className={`${adminTdClass} tabular-nums`}>{formatNumberFa(row.reserved_quantity)}</td>
                    <td className={`${adminTdClass} font-medium tabular-nums`}>{formatNumberFa(row.available_quantity)}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        <AdminPagination page={balancePage} hasNext={balances.hasNext} count={balances.count} disabled={balances.loading} onPageChange={setBalancePage} />
      </div>

      <div className={adminTableCardClass}>
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-outline-variant px-5 py-4">
          <h2 className="admin-card-title">گردش موجودی</h2>
          <select
            className={`${adminFieldClass} sm:w-56`}
            value={movementType}
            onChange={(event) => {
              setMovementType(event.target.value)
              setMovementPage(1)
            }}
            aria-label="فیلتر نوع حرکت"
          >
            <option value="">همه حرکت‌ها</option>
            {Object.entries(movementTypeLabels).map(([key, label]) => (
              <option key={key} value={key}>{label}</option>
            ))}
          </select>
        </div>
        {movements.error && <p role="alert" className="p-4 text-body-sm text-error">{movements.error}</p>}
        <div className="overflow-x-auto">
          <table className="w-full min-w-[820px] text-right text-body-sm">
            <thead className="bg-surface-container text-on-surface-muted">
              <tr>
                <th className={adminThClass}>زمان</th>
                <th className={adminThClass}>انبار</th>
                <th className={adminThClass}>SKU</th>
                <th className={adminThClass}>وضعیت کالا</th>
                <th className={adminThClass}>نوع حرکت</th>
                <th className={adminThClass}>تغییر</th>
                <th className={adminThClass}>دلیل</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant">
              {movements.loading ? (
                <tr><td colSpan={7} className="px-5 py-10 text-center text-on-surface-muted">در حال دریافت حرکت‌ها…</td></tr>
              ) : movements.error ? (
                <tr><td colSpan={7} className="px-5 py-10 text-center text-error">دریافت حرکت‌ها ممکن نشد.</td></tr>
              ) : movements.rows.length === 0 ? (
                <tr><td colSpan={7} className="px-5 py-10 text-center text-on-surface-muted">حرکتی ثبت نشده است.</td></tr>
              ) : (
                movements.rows.map((row) => (
                  <tr key={row.id}>
                    <td className={`${adminTdClass} whitespace-nowrap`}>{formatDateTime(row.created_at)}</td>
                    <td className={adminTdClass}>{row.warehouse_code || warehouseName(row.warehouse)}</td>
                    <td dir="ltr" className={adminTdClass}>{row.sku}</td>
                    <td className={adminTdClass}>{labelFor(stockConditionLabels, row.stock_condition)}</td>
                    <td className={adminTdClass}>{labelFor(movementTypeLabels, row.movement_type)}</td>
                    <td className={`${adminTdClass} tabular-nums ${row.quantity_delta < 0 ? 'text-error' : ''}`}>
                      {row.quantity_delta > 0 ? '+' : ''}{formatNumberFa(row.quantity_delta)}
                    </td>
                    <td className={adminTdClass}>{row.reason || '—'}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        <AdminPagination page={movementPage} hasNext={movements.hasNext} count={movements.count} disabled={movements.loading} onPageChange={setMovementPage} />
      </div>

      <Modal open={warehouseOpen} onClose={() => setWarehouseOpen(false)} title={warehouseEditing ? 'ویرایش انبار' : 'انبار جدید'} size="md">
        <form className="flex flex-col gap-gutter-md" onSubmit={(event) => void saveWarehouse(event)}>
          {warehouseError && <p role="alert" className="text-body-sm text-error">{warehouseError}</p>}
          <div className="grid gap-gutter-md sm:grid-cols-2">
            <Input label="کد انبار" required dir="ltr" value={warehouseDraft.code} onChange={(event) => setWarehouseDraft({ ...warehouseDraft, code: event.target.value })} />
            <Input label="نام انبار" required value={warehouseDraft.name} onChange={(event) => setWarehouseDraft({ ...warehouseDraft, name: event.target.value })} />
          </div>
          <div className="flex flex-wrap gap-gutter-lg">
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={warehouseDraft.active} onChange={(event) => setWarehouseDraft({ ...warehouseDraft, active: event.target.checked })} />
              فعال
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={warehouseDraft.isDefault} onChange={(event) => setWarehouseDraft({ ...warehouseDraft, isDefault: event.target.checked })} />
              انبار پیش‌فرض
            </label>
          </div>
          <div className="flex justify-end gap-gutter-sm border-t border-outline-variant pt-gutter-md">
            <Button type="button" variant="secondary" onClick={() => setWarehouseOpen(false)}>انصراف</Button>
            <Button type="submit" isLoading={warehouseBusy}>ذخیره</Button>
          </div>
        </form>
      </Modal>

      <Modal open={recordOpen} onClose={() => setRecordOpen(false)} title="ثبت حرکت کالا" size="lg">
        {recordOpen && (warehouses.loading
          ? <p role="status" className="text-body-sm text-on-surface-muted">در حال دریافت انبارها…</p>
          : warehouses.error
            ? <p role="alert" className="text-body-sm text-error">{warehouses.error}</p>
            : activeWarehouses.length === 0
              ? <p className="text-body-sm text-on-surface-muted">برای ثبت حرکت، ابتدا یک انبار فعال ایجاد کنید.</p>
              : <RecordMovementForm warehouses={activeWarehouses} onSaved={stockChanged} />)}
      </Modal>

      <Modal open={conditionOpen} onClose={() => setConditionOpen(false)} title="تغییر وضعیت کالا" size="lg">
        {conditionOpen && (warehouses.loading
          ? <p role="status" className="text-body-sm text-on-surface-muted">در حال دریافت انبارها…</p>
          : warehouses.error
            ? <p role="alert" className="text-body-sm text-error">{warehouses.error}</p>
            : activeWarehouses.length === 0
              ? <p className="text-body-sm text-on-surface-muted">برای تغییر وضعیت، ابتدا یک انبار فعال ایجاد کنید.</p>
              : <ChangeConditionForm warehouses={activeWarehouses} onSaved={stockChanged} />)}
      </Modal>
    </section>
  )
}
