import { useState } from 'react'
import type { FormEvent } from 'react'
import { Button } from '@/shared/ui/Button'
import { Input } from '@/shared/ui/Input'
import { listAdminProducts } from './adminCatalogApi'
import { changeStockCondition, recordStockMovement } from './adminInventoryApi'
import type { AdminWarehouse, StockCondition, StockMovementType } from './adminInventoryApi'
import { adminErrorMessage, adminFieldClass, newIdempotencyKey } from './adminShared'
import { movementTypeLabels, stockConditionLabels } from './adminStockLabels'
import { useLoadedList } from './useAdminData'

const recordableMovementTypes: StockMovementType[] = ['receipt', 'return', 'adjustment', 'disposal']

function WarehouseSelect({
  warehouses,
  value,
  onChange,
}: {
  warehouses: AdminWarehouse[]
  value: string
  onChange: (value: string) => void
}) {
  return (
    <label className="flex flex-col gap-gutter-xs">
      <span className="font-label text-label-md">انبار</span>
      <select required className={adminFieldClass} value={value} onChange={(event) => onChange(event.target.value)}>
        <option value="">انتخاب انبار</option>
        {warehouses.map((warehouse) => (
          <option key={warehouse.id} value={warehouse.id}>{warehouse.name} ({warehouse.code})</option>
        ))}
      </select>
    </label>
  )
}

function ConditionSelect({
  label,
  value,
  onChange,
}: {
  label: string
  value: StockCondition
  onChange: (value: StockCondition) => void
}) {
  return (
    <label className="flex flex-col gap-gutter-xs">
      <span className="font-label text-label-md">{label}</span>
      <select className={adminFieldClass} value={value} onChange={(event) => onChange(event.target.value as StockCondition)}>
        {Object.entries(stockConditionLabels).map(([key, text]) => (
          <option key={key} value={key}>{text}</option>
        ))}
      </select>
    </label>
  )
}

export function VariantSelect({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const products = useLoadedList(listAdminProducts)
  return (
    <label className="flex flex-col gap-gutter-xs">
      <span className="font-label text-label-md">مدل کالا</span>
      <select required className={adminFieldClass} value={value} onChange={(event) => onChange(event.target.value)} disabled={products.loading || !!products.error}>
        <option value="">انتخاب مدل</option>
        {products.items.flatMap((product) =>
          product.variants.filter((variant) => variant.is_active).map((variant) => (
            <option key={variant.id} value={variant.id}>{product.name} — {variant.sku}</option>
          )),
        )}
      </select>
      {products.loading && <span role="status" className="text-body-xs text-on-surface-muted">در حال دریافت مدل‌ها…</span>}
      {products.error && <span role="alert" className="text-body-xs text-error">{products.error}</span>}
      {!products.loading && !products.error && products.items.every((product) => product.variants.every((variant) => !variant.is_active)) && (
        <span className="text-body-xs text-on-surface-muted">مدل فعالی برای انتخاب وجود ندارد.</span>
      )}
    </label>
  )
}

export function RecordMovementForm({ warehouses, onSaved }: { warehouses: AdminWarehouse[]; onSaved: () => void }) {
  const [warehouse, setWarehouse] = useState('')
  const [variant, setVariant] = useState('')
  const [condition, setCondition] = useState<StockCondition>('sellable')
  const [movementType, setMovementType] = useState<StockMovementType>('receipt')
  const [quantity, setQuantity] = useState('')
  const [reason, setReason] = useState('')
  const [idempotencyKey] = useState(newIdempotencyKey)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await recordStockMovement({
        warehouse,
        product_variant: variant,
        stock_condition: condition,
        movement_type: movementType,
        quantity_delta: Number(quantity),
        idempotency_key: idempotencyKey,
        reason: reason.trim(),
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
        <WarehouseSelect warehouses={warehouses} value={warehouse} onChange={setWarehouse} />
        <VariantSelect value={variant} onChange={setVariant} />
        <ConditionSelect label="وضعیت کالا" value={condition} onChange={setCondition} />
        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md">نوع حرکت</span>
          <select className={adminFieldClass} value={movementType} onChange={(event) => setMovementType(event.target.value as StockMovementType)}>
            {recordableMovementTypes.map((type) => (
              <option key={type} value={type}>{movementTypeLabels[type]}</option>
            ))}
          </select>
        </label>
        <Input
          label="تعداد تغییر"
          required
          type="number"
          step={1}
          inputMode="numeric"
          value={quantity}
          onChange={(event) => setQuantity(event.target.value)}
          helperText="ورود و برگشت کالا عدد مثبت، اسقاط کالا عدد منفی و اصلاح موجودی هر عدد غیرصفر."
        />
        <Input label="دلیل" required maxLength={255} value={reason} onChange={(event) => setReason(event.target.value)} />
      </div>
      <div className="flex justify-end gap-gutter-sm border-t border-outline-variant pt-gutter-md">
        <Button type="submit" isLoading={busy}>ثبت حرکت</Button>
      </div>
    </form>
  )
}

export function ChangeConditionForm({ warehouses, onSaved }: { warehouses: AdminWarehouse[]; onSaved: () => void }) {
  const [warehouse, setWarehouse] = useState('')
  const [variant, setVariant] = useState('')
  const [source, setSource] = useState<StockCondition>('sellable')
  const [destination, setDestination] = useState<StockCondition>('quarantine')
  const [quantity, setQuantity] = useState('')
  const [reason, setReason] = useState('')
  const [idempotencyKey] = useState(newIdempotencyKey)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await changeStockCondition({
        warehouse,
        product_variant: variant,
        source_condition: source,
        destination_condition: destination,
        quantity: Number(quantity),
        idempotency_key: idempotencyKey,
        reason: reason.trim(),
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
        <WarehouseSelect warehouses={warehouses} value={warehouse} onChange={setWarehouse} />
        <VariantSelect value={variant} onChange={setVariant} />
        <ConditionSelect label="از وضعیت" value={source} onChange={setSource} />
        <ConditionSelect label="به وضعیت" value={destination} onChange={setDestination} />
        <Input label="تعداد" required type="number" min="1" step={1} inputMode="numeric" value={quantity} onChange={(event) => setQuantity(event.target.value)} />
        <Input label="دلیل (اختیاری)" maxLength={200} value={reason} onChange={(event) => setReason(event.target.value)} />
      </div>
      <div className="flex justify-end gap-gutter-sm border-t border-outline-variant pt-gutter-md">
        <Button type="submit" isLoading={busy} disabled={source === destination}>ثبت تغییر وضعیت</Button>
      </div>
    </form>
  )
}
