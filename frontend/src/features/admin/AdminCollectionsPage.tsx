import { useState } from 'react'
import type { FormEvent } from 'react'
import { ListPlus, Pencil, Plus, Power, RefreshCw, Trash2 } from 'lucide-react'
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
import { listAdminProducts } from './adminCatalogApi'
import type { AdminProduct } from './adminCatalogApi'
import {
  addCollectionProduct,
  createAdminCollection,
  deactivateAdminCollection,
  removeCollectionProduct,
  updateAdminCollection,
  updateCollectionProductPosition,
} from './adminTaxonomyApi'
import type { AdminCollectionPayload, AdminCollectionProductRow, AdminCollectionRow } from './adminTaxonomyApi'
import { useAdminList, useLoadedList } from './useAdminData'

type CollectionDraft = { name: string; slug: string; description: string; active: boolean }

const emptyDraft: CollectionDraft = { name: '', slug: '', description: '', active: true }
const noAdminProducts = (): Promise<AdminProduct[]> => Promise.resolve([])

function CollectionProductsPanel({
  collectionId,
  canAdd,
  canChange,
  canDelete,
  canViewProducts,
}: {
  collectionId: string
  canAdd: boolean
  canChange: boolean
  canDelete: boolean
  canViewProducts: boolean
}) {
  const [page, setPage] = useState(1)
  const members = useAdminList<AdminCollectionProductRow>(`/admin/catalog/collections/${collectionId}/products/`, {}, page)
  const products = useLoadedList(canAdd && canViewProducts ? listAdminProducts : noAdminProducts)
  const [productId, setProductId] = useState('')
  const [position, setPosition] = useState('0')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function addProduct(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!productId) return
    setBusy(true)
    setError('')
    try {
      await addCollectionProduct(collectionId, productId, Number(position) || 0)
      setProductId('')
      setPosition('0')
      members.reload()
    } catch (cause) {
      setError(adminErrorMessage(cause))
    } finally {
      setBusy(false)
    }
  }

  async function changePosition(row: AdminCollectionProductRow) {
    const next = window.prompt('ترتیب جدید محصول را وارد کنید', String(row.position))
    if (next === null) return
    const value = Number(next)
    if (!Number.isInteger(value) || value < 0) {
      setError('ترتیب باید عدد صحیح و بزرگ‌تر یا مساوی صفر باشد.')
      return
    }
    setError('')
    try {
      await updateCollectionProductPosition(collectionId, row.product_id, value)
      members.reload()
    } catch (cause) {
      setError(adminErrorMessage(cause))
    }
  }

  async function removeProduct(row: AdminCollectionProductRow) {
    if (!window.confirm(`«${row.product_name}» از این مجموعه حذف شود؟`)) return
    setError('')
    try {
      await removeCollectionProduct(collectionId, row.product_id)
      members.reload()
    } catch (cause) {
      setError(adminErrorMessage(cause))
    }
  }

  const memberIds = new Set(members.rows.map((row) => row.product_id))
  const available = products.items.filter((product) => !memberIds.has(product.id))

  return (
    <div className="flex flex-col gap-gutter-md">
      {(error || members.error) && (
        <p role="alert" className="text-body-sm text-error">{error || members.error}</p>
      )}

      <div className="overflow-x-auto">
        <table className="w-full text-right text-body-sm">
          <thead>
            <tr className="border-b border-outline-variant">
              <th className="p-2 font-medium">محصول</th>
              <th className="p-2 font-medium">SKU ها</th>
              <th className="p-2 font-medium">ترتیب</th>
              <th className="p-2 font-medium">عملیات</th>
            </tr>
          </thead>
          <tbody>
            {members.loading ? (
              <tr><td colSpan={4} className="p-4 text-center text-on-surface-muted">در حال دریافت…</td></tr>
            ) : members.error ? (
              <tr><td colSpan={4} className="p-4 text-center text-error">دریافت محصولات مجموعه ممکن نشد.</td></tr>
            ) : members.rows.length === 0 ? (
              <tr><td colSpan={4} className="p-4 text-center text-on-surface-muted">محصولی در این مجموعه نیست.</td></tr>
            ) : (
              members.rows.map((row) => (
                <tr key={row.id} className="border-b border-outline-variant">
                  <td className="p-2">{row.product_name}</td>
                  <td dir="ltr" className="p-2 text-on-surface-muted">{row.sku_list.join(', ') || '—'}</td>
                  <td className="p-2 tabular-nums">{row.position}</td>
                  <td className="p-2">
                    {(canChange || canDelete) && (
                      <div className="flex gap-1 whitespace-nowrap">
                        {canChange && (
                          <Button size="sm" variant="ghost" leadingIcon={<Pencil size={14} />} onClick={() => void changePosition(row)}>
                            ترتیب
                          </Button>
                        )}
                        {canDelete && (
                          <Button size="sm" variant="ghost" leadingIcon={<Trash2 size={14} />} onClick={() => void removeProduct(row)}>
                            حذف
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
      <AdminPagination page={page} hasNext={members.hasNext} count={members.count} disabled={members.loading} onPageChange={setPage} />

      {products.loading && <p role="status" className="text-body-xs text-on-surface-muted">در حال دریافت فهرست محصولات…</p>}
      {products.error && <p role="alert" className="text-body-xs text-error">{products.error}</p>}
      {canAdd && !canViewProducts && <p role="alert" className="text-body-xs text-error">برای انتخاب محصول، مجوز مشاهده محصولات لازم است.</p>}
      {canAdd && canViewProducts && (
        <form onSubmit={(event) => void addProduct(event)} className="grid gap-gutter-sm border-t border-outline-variant pt-gutter-md sm:grid-cols-3">
          <label className="flex flex-col gap-gutter-xs sm:col-span-2">
            <span className="font-label text-label-md">افزودن محصول</span>
            <select className={adminFieldClass} value={productId} onChange={(event) => setProductId(event.target.value)} required>
              <option value="">انتخاب محصول</option>
              {available.map((product) => (
                <option key={product.id} value={product.id}>{product.name}</option>
              ))}
            </select>
          </label>
          <Input label="ترتیب" type="number" min="0" inputMode="numeric" value={position} onChange={(event) => setPosition(event.target.value)} />
          <div className="sm:col-span-3">
            <Button type="submit" size="sm" isLoading={busy} leadingIcon={<ListPlus size={14} />} disabled={!productId}>
              افزودن به مجموعه
            </Button>
          </div>
        </form>
      )}
    </div>
  )
}

export function AdminCollectionsPage() {
  const { user } = useAuth()
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [activeFilter, setActiveFilter] = useState('')
  const collections = useAdminList<AdminCollectionRow>(
    '/admin/catalog/collections/',
    { search: search.trim() || undefined, is_active: activeFilter || undefined },
    page,
  )
  const [editing, setEditing] = useState<AdminCollectionRow | null>(null)
  const [editorOpen, setEditorOpen] = useState(false)
  const [draft, setDraft] = useState<CollectionDraft>(emptyDraft)
  const [busy, setBusy] = useState(false)
  const [formError, setFormError] = useState('')
  const [actionError, setActionError] = useState('')
  const [membersOf, setMembersOf] = useState<AdminCollectionRow | null>(null)
  const canAdd = hasPermission(user, 'catalog.add_collection')
  const canChange = hasPermission(user, 'catalog.change_collection')
  const canAddMembers = hasPermission(user, 'catalog.add_productcollection')
  const canChangeMembers = hasPermission(user, 'catalog.change_productcollection')
  const canDeleteMembers = hasPermission(user, 'catalog.delete_productcollection')
  const canViewProducts = hasPermission(user, 'catalog.view_product')

  function openCreate() {
    setEditing(null)
    setDraft(emptyDraft)
    setFormError('')
    setEditorOpen(true)
  }

  function openEdit(row: AdminCollectionRow) {
    setEditing(row)
    setDraft({ name: row.name, slug: row.slug, description: row.description, active: row.is_active })
    setFormError('')
    setEditorOpen(true)
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setFormError('')
    const payload: AdminCollectionPayload = {
      name: draft.name.trim(),
      slug: draft.slug.trim(),
      description: draft.description.trim(),
      is_active: draft.active,
    }
    try {
      if (editing) await updateAdminCollection(editing.id, payload)
      else await createAdminCollection(payload)
      setEditorOpen(false)
      collections.reload()
    } catch (cause) {
      setFormError(adminErrorMessage(cause))
    } finally {
      setBusy(false)
    }
  }

  async function deactivate(row: AdminCollectionRow) {
    if (!window.confirm(`مجموعه «${row.name}» غیرفعال شود؟`)) return
    setActionError('')
    try {
      await deactivateAdminCollection(row.id)
      collections.reload()
    } catch (cause) {
      setActionError(adminErrorMessage(cause))
    }
  }

  return (
    <section dir="rtl" className="flex flex-col gap-gutter-lg">
      <div className="flex flex-col gap-5">
        <AdminPageHeader
          eyebrow="مدیریت کاتالوگ"
          title="مجموعه‌ها"
          description="مجموعه‌های محصولات و ترتیب نمایش آن‌ها"
          actions={
            <>
              <Button variant="secondary" leadingIcon={<RefreshCw size={16} />} onClick={() => collections.reload()} disabled={collections.loading}>
                به‌روزرسانی
              </Button>
              {canAdd && (
                <Button leadingIcon={<Plus size={16} />} onClick={openCreate}>
                  افزودن مجموعه
                </Button>
              )}
            </>
          }
        />

        {(collections.error || actionError) && (
          <p role="alert" className="border border-error/40 bg-error/5 p-4 text-body-sm text-error">
            {collections.error || actionError}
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
            aria-label="جستجوی مجموعه"
          />
          <select
            className={`${adminFieldClass} sm:w-48`}
            value={activeFilter}
            onChange={(event) => {
              setActiveFilter(event.target.value)
              setPage(1)
            }}
            aria-label="فیلتر وضعیت مجموعه"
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
              {collections.loading ? (
                <tr>
                  <td colSpan={4} className="px-5 py-14 text-center text-on-surface-muted">در حال دریافت مجموعه‌ها…</td>
                </tr>
              ) : collections.error ? (
                <tr><td colSpan={4} className="px-5 py-14 text-center text-error">دریافت مجموعه‌ها ممکن نشد.</td></tr>
              ) : collections.rows.length === 0 ? (
                <tr>
                  <td colSpan={4} className="px-5 py-14 text-center text-on-surface-muted">مجموعه‌ای پیدا نشد.</td>
                </tr>
              ) : (
                collections.rows.map((row) => (
                  <tr key={row.id} className="transition-colors hover:bg-surface-container/60">
                    <td className={`${adminTdClass} font-medium`}>{row.name}</td>
                    <td dir="ltr" className={`${adminTdClass} text-on-surface-muted`}>{row.slug}</td>
                    <td className={adminTdClass}>
                      <Badge variant={row.is_active ? 'sage' : 'outline'}>{row.is_active ? 'فعال' : 'غیرفعال'}</Badge>
                    </td>
                    <td className={adminTdClass}>
                      <div className="flex items-center gap-1 whitespace-nowrap">
                        <Button size="sm" variant="ghost" onClick={() => setMembersOf(row)}>
                          محصولات
                        </Button>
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
        <AdminPagination page={page} hasNext={collections.hasNext} count={collections.count} disabled={collections.loading} onPageChange={setPage} />
      </div>

      <Modal open={editorOpen} onClose={() => setEditorOpen(false)} title={editing ? 'ویرایش مجموعه' : 'مجموعه جدید'} size="md">
        <form className="flex flex-col gap-gutter-md" onSubmit={(event) => void save(event)}>
          {formError && <p role="alert" className="text-body-sm text-error">{formError}</p>}
          <div className="grid gap-gutter-md sm:grid-cols-2">
            <Input label="نام مجموعه" required value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} />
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

      <Modal open={membersOf !== null} onClose={() => setMembersOf(null)} title={`محصولات مجموعه${membersOf ? `: ${membersOf.name}` : ''}`} size="lg">
        {membersOf && (
          <CollectionProductsPanel
            collectionId={membersOf.id}
            canAdd={canAddMembers}
            canChange={canChangeMembers}
            canDelete={canDeleteMembers}
            canViewProducts={canViewProducts}
          />
        )}
      </Modal>
    </section>
  )
}
