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
  hasPermission,
  labelFor,
} from './adminShared'
import {
  createAdminAttribute,
  createAttributeOption,
  deactivateAttributeOption,
  updateAdminAttribute,
  updateAttributeOption,
} from './adminTaxonomyApi'
import type { AdminAttributeDataType, AdminAttributePayload, AdminAttributeRow, AdminAttributeScope, AdminAttributeOptionRow } from './adminTaxonomyApi'
import { useAdminList } from './useAdminData'

const dataTypeLabels: Record<string, string> = {
  text: 'متن',
  integer: 'عدد صحیح',
  decimal: 'عدد اعشاری',
  boolean: 'بله/خیر',
  option: 'گزینه',
}

const scopeLabels: Record<string, string> = {
  product: 'محصول',
  variant: 'مدل (مثلاً رنگ و سایز)',
}

type AttributeDraft = {
  name: string
  slug: string
  dataType: AdminAttributeDataType
  scope: AdminAttributeScope
  filterable: boolean
  displayable: boolean
}

const emptyDraft: AttributeDraft = {
  name: '',
  slug: '',
  dataType: 'option',
  scope: 'variant',
  filterable: true,
  displayable: true,
}

function AttributeOptionsPanel({
  attribute,
  canAdd,
  canChange,
}: {
  attribute: AdminAttributeRow
  canAdd: boolean
  canChange: boolean
}) {
  const [page, setPage] = useState(1)
  const options = useAdminList<AdminAttributeOptionRow>(`/admin/catalog/attributes/${attribute.id}/options/`, {}, page)
  const [editing, setEditing] = useState<AdminAttributeOptionRow | null>(null)
  const [value, setValue] = useState('')
  const [position, setPosition] = useState('0')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  function startEdit(row: AdminAttributeOptionRow) {
    setEditing(row)
    setValue(row.value)
    setPosition(String(row.position))
    setError('')
  }

  function reset() {
    setEditing(null)
    setValue('')
    setPosition('0')
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    const payload = { value: value.trim(), position: Number(position) || 0 }
    try {
      if (editing) await updateAttributeOption(attribute.id, editing.id, payload)
      else await createAttributeOption(attribute.id, payload)
      reset()
      options.reload()
    } catch (cause) {
      setError(adminErrorMessage(cause))
    } finally {
      setBusy(false)
    }
  }

  async function deactivate(row: AdminAttributeOptionRow) {
    if (!window.confirm(`گزینه «${row.value}» غیرفعال شود؟`)) return
    setError('')
    try {
      await deactivateAttributeOption(attribute.id, row.id)
      options.reload()
    } catch (cause) {
      setError(adminErrorMessage(cause))
    }
  }

  return (
    <div className="flex flex-col gap-gutter-md">
      {(error || options.error) && <p role="alert" className="text-body-sm text-error">{error || options.error}</p>}

      <div className="overflow-x-auto">
        <table className="w-full text-right text-body-sm">
          <thead>
            <tr className="border-b border-outline-variant">
              <th className="p-2 font-medium">مقدار</th>
              <th className="p-2 font-medium">ترتیب</th>
              <th className="p-2 font-medium">وضعیت</th>
              <th className="p-2 font-medium">عملیات</th>
            </tr>
          </thead>
          <tbody>
            {options.loading ? (
              <tr><td colSpan={4} className="p-4 text-center text-on-surface-muted">در حال دریافت…</td></tr>
            ) : options.error ? (
              <tr><td colSpan={4} className="p-4 text-center text-error">دریافت گزینه‌ها ممکن نشد.</td></tr>
            ) : options.rows.length === 0 ? (
              <tr><td colSpan={4} className="p-4 text-center text-on-surface-muted">گزینه‌ای ثبت نشده است.</td></tr>
            ) : (
              options.rows.map((row) => (
                <tr key={row.id} className="border-b border-outline-variant">
                  <td className="p-2">{row.value}</td>
                  <td className="p-2 tabular-nums">{formatNumberFa(row.position)}</td>
                  <td className="p-2">{row.is_active ? 'فعال' : 'غیرفعال'}</td>
                  <td className="p-2">
                    {canChange && (
                      <div className="flex gap-1 whitespace-nowrap">
                        {canChange && (
                          <Button size="sm" variant="ghost" leadingIcon={<Pencil size={14} />} onClick={() => startEdit(row)}>
                            ویرایش
                          </Button>
                        )}
                        {canChange && row.is_active && (
                          <Button size="sm" variant="ghost" onClick={() => void deactivate(row)}>
                            غیرفعال
                          </Button>
                        )}
                      </div>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
      <AdminPagination page={page} hasNext={options.hasNext} count={options.count} disabled={options.loading} onPageChange={setPage} />

      {(canAdd || (editing !== null && canChange)) && attribute.data_type === 'option' && (
        <form onSubmit={(event) => void submit(event)} className="grid gap-gutter-sm border-t border-outline-variant pt-gutter-md sm:grid-cols-3">
          <Input label="مقدار گزینه" required value={value} onChange={(event) => setValue(event.target.value)} />
          <Input label="ترتیب" type="number" min="0" inputMode="numeric" value={position} onChange={(event) => setPosition(event.target.value)} />
          <div className="flex items-end gap-2">
            <Button type="submit" size="sm" isLoading={busy}>{editing ? 'ذخیره گزینه' : 'افزودن گزینه'}</Button>
            {editing && (
              <Button type="button" size="sm" variant="secondary" onClick={reset}>
                لغو
              </Button>
            )}
          </div>
        </form>
      )}
    </div>
  )
}

export function AdminAttributesPage() {
  const { user } = useAuth()
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const attributes = useAdminList<AdminAttributeRow>('/admin/catalog/attributes/', { search: search.trim() || undefined }, page)
  const [editing, setEditing] = useState<AdminAttributeRow | null>(null)
  const [editorOpen, setEditorOpen] = useState(false)
  const [draft, setDraft] = useState<AttributeDraft>(emptyDraft)
  const [busy, setBusy] = useState(false)
  const [formError, setFormError] = useState('')
  const [optionsOf, setOptionsOf] = useState<AdminAttributeRow | null>(null)
  const canAdd = hasPermission(user, 'catalog.add_attribute')
  const canChange = hasPermission(user, 'catalog.change_attribute')
  const canViewOptions = hasPermission(user, 'catalog.view_attributeoption')
  const canAddOptions = hasPermission(user, 'catalog.add_attributeoption')
  const canChangeOptions = hasPermission(user, 'catalog.change_attributeoption')

  function openCreate() {
    setEditing(null)
    setDraft(emptyDraft)
    setFormError('')
    setEditorOpen(true)
  }

  function openEdit(row: AdminAttributeRow) {
    setEditing(row)
    setDraft({
      name: row.name,
      slug: row.slug,
      dataType: row.data_type,
      scope: row.scope,
      filterable: row.is_filterable,
      displayable: row.is_displayable,
    })
    setFormError('')
    setEditorOpen(true)
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setFormError('')
    const payload: AdminAttributePayload = {
      name: draft.name.trim(),
      slug: draft.slug.trim(),
      data_type: draft.dataType,
      scope: draft.scope,
      is_filterable: draft.filterable,
      is_displayable: draft.displayable,
    }
    try {
      if (editing) await updateAdminAttribute(editing.id, payload)
      else await createAdminAttribute(payload)
      setEditorOpen(false)
      attributes.reload()
    } catch (cause) {
      setFormError(adminErrorMessage(cause))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section dir="rtl" className="flex flex-col gap-gutter-lg">
      <div className="flex flex-col gap-5">
        <AdminPageHeader
          eyebrow="مدیریت کاتالوگ"
          title="ویژگی‌ها"
          description="تعریف ویژگی‌هایی مانند رنگ و سایز و گزینه‌های هر ویژگی"
          actions={
            <>
              <Button variant="secondary" leadingIcon={<RefreshCw size={16} />} onClick={() => attributes.reload()} disabled={attributes.loading}>
                به‌روزرسانی
              </Button>
              {canAdd && (
                <Button leadingIcon={<Plus size={16} />} onClick={openCreate}>
                  افزودن ویژگی
                </Button>
              )}
            </>
          }
        />

        {attributes.error && (
          <p role="alert" className="border border-error/40 bg-error/5 p-4 text-body-sm text-error">{attributes.error}</p>
        )}

        <div className="admin-card">
          <input
            className={adminFieldClass}
            value={search}
            onChange={(event) => {
              setSearch(event.target.value)
              setPage(1)
            }}
            placeholder="جستجوی نام یا نامک ویژگی"
            aria-label="جستجوی ویژگی"
          />
        </div>
      </div>

      <div className={adminTableCardClass}>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-right text-body-sm">
            <thead className="bg-surface-container text-on-surface-muted">
              <tr>
                <th className={adminThClass}>نام</th>
                <th className={adminThClass}>نوع داده</th>
                <th className={adminThClass}>دامنه</th>
                <th className={adminThClass}>فیلتر و نمایش</th>
                <th className={adminThClass}>عملیات</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant">
              {attributes.loading ? (
                <tr>
                  <td colSpan={5} className="px-5 py-14 text-center text-on-surface-muted">در حال دریافت ویژگی‌ها…</td>
                </tr>
              ) : attributes.error ? (
                <tr><td colSpan={5} className="px-5 py-14 text-center text-error">دریافت ویژگی‌ها ممکن نشد.</td></tr>
              ) : attributes.rows.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-5 py-14 text-center text-on-surface-muted">ویژگی‌ای پیدا نشد.</td>
                </tr>
              ) : (
                attributes.rows.map((row) => (
                  <tr key={row.id} className="transition-colors hover:bg-surface-container/60">
                    <td className={`${adminTdClass} font-medium`}>
                      {row.name}
                      <div dir="ltr" className="mt-1 text-body-xs font-normal text-on-surface-muted">{row.slug}</div>
                    </td>
                    <td className={adminTdClass}>{labelFor(dataTypeLabels, row.data_type)}</td>
                    <td className={adminTdClass}>{labelFor(scopeLabels, row.scope)}</td>
                    <td className={adminTdClass}>
                      <div className="flex flex-wrap gap-1">
                        {row.is_filterable && <Badge variant="rose">فیلتر</Badge>}
                        {row.is_displayable && <Badge variant="sage">نمایش</Badge>}
                      </div>
                    </td>
                    <td className={adminTdClass}>
                      <div className="flex items-center gap-1 whitespace-nowrap">
                        {canViewOptions && row.data_type === 'option' && (
                          <Button size="sm" variant="ghost" onClick={() => setOptionsOf(row)}>
                            گزینه‌ها
                          </Button>
                        )}
                        {canChange && (
                          <Button size="sm" variant="ghost" leadingIcon={<Pencil size={14} />} onClick={() => openEdit(row)}>
                            ویرایش
                          </Button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        <AdminPagination page={page} hasNext={attributes.hasNext} count={attributes.count} disabled={attributes.loading} onPageChange={setPage} />
      </div>

      <Modal open={editorOpen} onClose={() => setEditorOpen(false)} title={editing ? 'ویرایش ویژگی' : 'ویژگی جدید'} size="md">
        <form className="flex flex-col gap-gutter-md" onSubmit={(event) => void save(event)}>
          {formError && <p role="alert" className="text-body-sm text-error">{formError}</p>}
          <div className="grid gap-gutter-md sm:grid-cols-2">
            <Input label="نام ویژگی" required value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} />
            <Input label="Slug" required dir="ltr" value={draft.slug} onChange={(event) => setDraft({ ...draft, slug: event.target.value })} />
            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md">نوع داده</span>
              <select className={adminFieldClass} value={draft.dataType} onChange={(event) => setDraft({ ...draft, dataType: event.target.value as AdminAttributeDataType })}>
                {Object.entries(dataTypeLabels).map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md">دامنه</span>
              <select className={adminFieldClass} value={draft.scope} onChange={(event) => setDraft({ ...draft, scope: event.target.value as AdminAttributeScope })}>
                {Object.entries(scopeLabels).map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
            </label>
          </div>
          <div className="flex flex-wrap gap-gutter-lg">
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={draft.filterable} onChange={(event) => setDraft({ ...draft, filterable: event.target.checked })} />
              قابل فیلتر
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={draft.displayable} onChange={(event) => setDraft({ ...draft, displayable: event.target.checked })} />
              قابل نمایش
            </label>
          </div>
          <p className="text-body-xs text-on-surface-muted">
            اگر ویژگی مقدار ثبت‌شده داشته باشد، تغییر نوع داده یا دامنه توسط سرور رد می‌شود.
          </p>
          <div className="flex justify-end gap-gutter-sm border-t border-outline-variant pt-gutter-md">
            <Button type="button" variant="secondary" onClick={() => setEditorOpen(false)}>انصراف</Button>
            <Button type="submit" isLoading={busy}>ذخیره</Button>
          </div>
        </form>
      </Modal>

      <Modal open={optionsOf !== null} onClose={() => setOptionsOf(null)} title={`گزینه‌های ویژگی${optionsOf ? `: ${optionsOf.name}` : ''}`} size="lg">
        {optionsOf && (
          <AttributeOptionsPanel
            attribute={optionsOf}
            canAdd={canAddOptions}
            canChange={canChangeOptions}
          />
        )}
      </Modal>
    </section>
  )
}
