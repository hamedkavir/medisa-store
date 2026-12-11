import { useState } from 'react'
import type { FormEvent } from 'react'
import { Pencil, Plus, Power, RefreshCw } from 'lucide-react'
import { useAuth } from '@/features/auth/useAuth'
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
import { createAdminBrand, deactivateAdminBrand, updateAdminBrand } from './adminTaxonomyApi'
import type { AdminBrandPayload, AdminBrandRow } from './adminTaxonomyApi'
import { useAdminList } from './useAdminData'

type BrandDraft = { name: string; slug: string; description: string; active: boolean }

const emptyDraft: BrandDraft = { name: '', slug: '', description: '', active: true }

export function AdminBrandsPage() {
  const { user } = useAuth()
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [activeFilter, setActiveFilter] = useState('')
  const brands = useAdminList<AdminBrandRow>(
    '/admin/catalog/brands/',
    { search: search.trim() || undefined, is_active: activeFilter || undefined },
    page,
  )
  const [editing, setEditing] = useState<AdminBrandRow | null>(null)
  const [editorOpen, setEditorOpen] = useState(false)
  const [draft, setDraft] = useState<BrandDraft>(emptyDraft)
  const [busy, setBusy] = useState(false)
  const [formError, setFormError] = useState('')
  const [actionError, setActionError] = useState('')
  const canAdd = hasPermission(user, 'catalog.add_brand')
  const canChange = hasPermission(user, 'catalog.change_brand')

  function openCreate() {
    setEditing(null)
    setDraft(emptyDraft)
    setFormError('')
    setEditorOpen(true)
  }

  function openEdit(row: AdminBrandRow) {
    setEditing(row)
    setDraft({ name: row.name, slug: row.slug, description: row.description, active: row.is_active })
    setFormError('')
    setEditorOpen(true)
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setFormError('')
    const payload: AdminBrandPayload = {
      name: draft.name.trim(),
      slug: draft.slug.trim(),
      description: draft.description.trim(),
      is_active: draft.active,
    }
    try {
      if (editing) await updateAdminBrand(editing.id, payload)
      else await createAdminBrand(payload)
      setEditorOpen(false)
      brands.reload()
    } catch (cause) {
      setFormError(adminErrorMessage(cause))
    } finally {
      setBusy(false)
    }
  }

  async function deactivate(row: AdminBrandRow) {
    if (!window.confirm(`برند «${row.name}» غیرفعال شود؟`)) return
    setActionError('')
    try {
      await deactivateAdminBrand(row.id)
      brands.reload()
    } catch (cause) {
      setActionError(adminErrorMessage(cause))
    }
  }

  return (
    <section dir="rtl" className="flex flex-col gap-gutter-lg">
      <div className="flex flex-col gap-5">
        <AdminPageHeader
          eyebrow="مدیریت کاتالوگ"
          title="برندها"
          description="برندهای نمایش‌داده‌شده روی محصولات"
          actions={
            <>
              <Button variant="secondary" leadingIcon={<RefreshCw size={16} />} onClick={() => brands.reload()} disabled={brands.loading}>
                به‌روزرسانی
              </Button>
              {canAdd && (
                <Button leadingIcon={<Plus size={16} />} onClick={openCreate}>
                  افزودن برند
                </Button>
              )}
            </>
          }
        />

        {(brands.error || actionError) && (
          <p role="alert" className="border border-error/40 bg-error/5 p-4 text-body-sm text-error">
            {brands.error || actionError}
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
            aria-label="جستجوی برند"
          />
          <select
            className={`${adminFieldClass} sm:w-48`}
            value={activeFilter}
            onChange={(event) => {
              setActiveFilter(event.target.value)
              setPage(1)
            }}
            aria-label="فیلتر وضعیت برند"
          >
            <option value="">همه</option>
            <option value="true">فعال</option>
            <option value="false">غیرفعال</option>
          </select>
        </div>
      </div>

      <div className={adminTableCardClass}>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[600px] text-right text-body-sm">
            <thead className="bg-surface-container text-on-surface-muted">
              <tr>
                <th className={adminThClass}>نام</th>
                <th className={adminThClass}>نامک</th>
                <th className={adminThClass}>وضعیت</th>
                <th className={adminThClass}>عملیات</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant">
              {brands.loading ? (
                <tr>
                  <td colSpan={4} className="px-5 py-14 text-center text-on-surface-muted">در حال دریافت برندها…</td>
                </tr>
              ) : brands.error ? (
                <tr><td colSpan={4} className="px-5 py-14 text-center text-error">دریافت برندها ممکن نشد.</td></tr>
              ) : brands.rows.length === 0 ? (
                <tr>
                  <td colSpan={4} className="px-5 py-14 text-center text-on-surface-muted">برندی پیدا نشد.</td>
                </tr>
              ) : (
                brands.rows.map((row) => (
                  <tr key={row.id} className="transition-colors hover:bg-surface-container/60">
                    <td className={`${adminTdClass} font-medium`}>{row.name}</td>
                    <td dir="ltr" className={`${adminTdClass} text-on-surface-muted`}>{row.slug}</td>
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
        <AdminPagination page={page} hasNext={brands.hasNext} count={brands.count} disabled={brands.loading} onPageChange={setPage} />
      </div>

      <Modal open={editorOpen} onClose={() => setEditorOpen(false)} title={editing ? 'ویرایش برند' : 'برند جدید'} size="md">
        <form className="flex flex-col gap-gutter-md" onSubmit={(event) => void save(event)}>
          {formError && <p role="alert" className="text-body-sm text-error">{formError}</p>}
          <div className="grid gap-gutter-md sm:grid-cols-2">
            <Input label="نام برند" required value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} />
            <Input label="Slug" required dir="ltr" value={draft.slug} onChange={(event) => setDraft({ ...draft, slug: event.target.value })} />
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
