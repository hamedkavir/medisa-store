import { useState } from 'react'
import type { FormEvent } from 'react'
import { Pencil, Plus, Power, RefreshCw } from 'lucide-react'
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
  hasPermission,
} from './adminShared'
import {
  createAdminCategory,
  deactivateAdminCategory,
  listAllAdminCategories,
  updateAdminCategory,
} from './adminTaxonomyApi'
import type { AdminCategoryPayload, AdminCategoryRow } from './adminTaxonomyApi'
import { useAdminList, useLoadedList } from './useAdminData'

type CategoryDraft = {
  name: string
  slug: string
  description: string
  parent: string
  position: string
  active: boolean
}

const emptyDraft: CategoryDraft = {
  name: '',
  slug: '',
  description: '',
  parent: '',
  position: '0',
  active: true,
}

export function AdminCategoriesPage() {
  const { user } = useAuth()
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [activeFilter, setActiveFilter] = useState('')
  const categories = useAdminList<AdminCategoryRow>(
    '/admin/catalog/categories/',
    { search: search.trim() || undefined, is_active: activeFilter || undefined },
    page,
  )
  const allCategories = useLoadedList(listAllAdminCategories)
  const [editing, setEditing] = useState<AdminCategoryRow | null>(null)
  const [editorOpen, setEditorOpen] = useState(false)
  const [draft, setDraft] = useState<CategoryDraft>(emptyDraft)
  const [busy, setBusy] = useState(false)
  const [formError, setFormError] = useState('')
  const [actionError, setActionError] = useState('')
  const canAdd = hasPermission(user, 'catalog.add_category')
  const canChange = hasPermission(user, 'catalog.change_category')

  function parentName(id: string | null) {
    if (!id) return '—'
    return allCategories.items.find((item) => item.id === id)?.name ?? '—'
  }

  function openCreate() {
    setEditing(null)
    setDraft(emptyDraft)
    setFormError('')
    setEditorOpen(true)
  }

  function openEdit(row: AdminCategoryRow) {
    setEditing(row)
    setDraft({
      name: row.name,
      slug: row.slug,
      description: row.description,
      parent: row.parent ?? '',
      position: String(row.position),
      active: row.is_active,
    })
    setFormError('')
    setEditorOpen(true)
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setFormError('')
    const payload: AdminCategoryPayload = {
      name: draft.name.trim(),
      slug: draft.slug.trim(),
      description: draft.description.trim(),
      parent: draft.parent || null,
      position: Number(draft.position) || 0,
      is_active: draft.active,
    }
    try {
      if (editing) await updateAdminCategory(editing.id, payload)
      else await createAdminCategory(payload)
      setEditorOpen(false)
      categories.reload()
      allCategories.reload()
    } catch (cause) {
      setFormError(adminErrorMessage(cause))
    } finally {
      setBusy(false)
    }
  }

  async function deactivate(row: AdminCategoryRow) {
    if (!window.confirm(`دسته‌بندی «${row.name}» غیرفعال شود؟`)) return
    setActionError('')
    try {
      await deactivateAdminCategory(row.id)
      categories.reload()
      allCategories.reload()
    } catch (cause) {
      setActionError(adminErrorMessage(cause))
    }
  }

  const shownError = categories.error || actionError || allCategories.error

  return (
    <section dir="rtl" className="flex flex-col gap-gutter-lg">
      <div className="flex flex-col gap-5">
        <AdminPageHeader
          eyebrow="مدیریت کاتالوگ"
          title="دسته‌بندی‌ها"
          description="ساختار درختی دسته‌بندی‌های فروشگاه"
          actions={
            <>
              <Button variant="secondary" leadingIcon={<RefreshCw size={16} />} onClick={() => categories.reload()} disabled={categories.loading}>
                به‌روزرسانی
              </Button>
              {canAdd && (
                <Button leadingIcon={<Plus size={16} />} onClick={openCreate}>
                  افزودن دسته‌بندی
                </Button>
              )}
            </>
          }
        />

        {shownError && (
          <p role="alert" className="border border-error/40 bg-error/5 p-4 text-body-sm text-error">
            {shownError}
          </p>
        )}

        <div className="admin-card flex flex-col gap-3 sm:flex-row">
          <input
            className={`${adminFieldClass} sm:flex-1`}
            value={search}
            onChange={(event) => {
              setSearch(event.target.value)
              setPage(1)
            }}
            placeholder="جستجوی نام یا نامک"
            aria-label="جستجوی دسته‌بندی"
          />
          <select
            className={`${adminFieldClass} sm:w-48`}
            value={activeFilter}
            onChange={(event) => {
              setActiveFilter(event.target.value)
              setPage(1)
            }}
            aria-label="فیلتر وضعیت دسته‌بندی"
          >
            <option value="">همه</option>
            <option value="true">فعال</option>
            <option value="false">غیرفعال</option>
          </select>
        </div>
      </div>

      <div className={adminTableCardClass}>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-right text-body-sm">
            <thead className="bg-surface-container text-on-surface-muted">
              <tr>
                <th className={adminThClass}>نام</th>
                <th className={adminThClass}>نامک</th>
                <th className={adminThClass}>والد</th>
                <th className={adminThClass}>ترتیب</th>
                <th className={adminThClass}>وضعیت</th>
                <th className={adminThClass}>عملیات</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant">
              {categories.loading ? (
                <tr>
                  <td colSpan={6} className="px-5 py-14 text-center text-on-surface-muted">
                    در حال دریافت دسته‌بندی‌ها…
                  </td>
                </tr>
              ) : categories.error ? (
                <tr><td colSpan={6} className="px-5 py-14 text-center text-error">دریافت دسته‌بندی‌ها ممکن نشد.</td></tr>
              ) : categories.rows.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-5 py-14 text-center text-on-surface-muted">
                    دسته‌بندی‌ای پیدا نشد.
                  </td>
                </tr>
              ) : (
                categories.rows.map((row) => (
                  <tr key={row.id} className="transition-colors hover:bg-surface-container/60">
                    <td className={`${adminTdClass} font-medium`}>{row.name}</td>
                    <td dir="ltr" className={`${adminTdClass} text-on-surface-muted`}>{row.slug}</td>
                    <td className={`${adminTdClass} text-on-surface-muted`}>{parentName(row.parent)}</td>
                    <td className={`${adminTdClass} tabular-nums`}>{formatNumberFa(row.position)}</td>
                    <td className={adminTdClass}>
                      <Badge variant={row.is_active ? 'sage' : 'outline'}>{row.is_active ? 'فعال' : 'غیرفعال'}</Badge>
                    </td>
                    <td className={adminTdClass}>
                      <div className="flex items-center gap-1 whitespace-nowrap">
                        {canChange && (
                          <Button size="sm" variant="ghost" leadingIcon={<Pencil size={14} />} onClick={() => openEdit(row)}>
                            ویرایش
                          </Button>
                        )}
                        {canChange && row.is_active && (
                          <Button size="sm" variant="ghost" leadingIcon={<Power size={14} />} onClick={() => void deactivate(row)}>
                            غیرفعال‌سازی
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
        <AdminPagination
          page={page}
          hasNext={categories.hasNext}
          count={categories.count}
          disabled={categories.loading}
          onPageChange={setPage}
        />
      </div>

      <Modal open={editorOpen} onClose={() => setEditorOpen(false)} title={editing ? 'ویرایش دسته‌بندی' : 'دسته‌بندی جدید'} size="md">
        <form className="flex flex-col gap-gutter-md" onSubmit={(event) => void save(event)}>
          {formError && <p role="alert" className="text-body-sm text-error">{formError}</p>}
          <div className="grid gap-gutter-md sm:grid-cols-2">
            <Input label="نام دسته‌بندی" required value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} />
            <Input label="Slug" required dir="ltr" value={draft.slug} onChange={(event) => setDraft({ ...draft, slug: event.target.value })} />
            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md">والد</span>
              <select className={adminFieldClass} value={draft.parent} onChange={(event) => setDraft({ ...draft, parent: event.target.value })}>
                <option value="">بدون والد (ریشه)</option>
                {allCategories.items
                  .filter((item) => item.id !== editing?.id)
                  .map((item) => (
                    <option key={item.id} value={item.id}>{item.name}</option>
                  ))}
              </select>
            </label>
            <Input label="ترتیب نمایش" type="number" min="0" inputMode="numeric" value={draft.position} onChange={(event) => setDraft({ ...draft, position: event.target.value })} />
          </div>
          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md">توضیحات</span>
            <textarea className={adminTextAreaClass} value={draft.description} onChange={(event) => setDraft({ ...draft, description: event.target.value })} />
          </label>
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={draft.active} onChange={(event) => setDraft({ ...draft, active: event.target.checked })} />
            فعال
          </label>
          <div className="flex justify-end gap-gutter-sm border-t border-outline-variant pt-gutter-md">
            <Button type="button" variant="secondary" onClick={() => setEditorOpen(false)}>انصراف</Button>
            <Button type="submit" isLoading={busy}>ذخیره</Button>
          </div>
        </form>
      </Modal>
    </section>
  )
}
