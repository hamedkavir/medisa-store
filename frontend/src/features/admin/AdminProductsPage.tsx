import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ImagePlus, Package, Pencil, Plus, Power, RefreshCw, Search, X } from 'lucide-react'
import { ApiError } from '@/shared/lib/api'
import { useAuth } from '@/features/auth/useAuth'
import { formatToman } from '@/shared/lib/format'
import { Badge } from '@/shared/ui/Badge'
import { Button } from '@/shared/ui/Button'
import { Input } from '@/shared/ui/Input'
import { Modal } from '@/shared/ui/Modal'
import { AdminPageHeader } from './components/AdminPageHeader'
import {
  createAdminProduct,
  createAdminVariant,
  deactivateAdminProduct,
  deactivateAdminVariant,
  listAdminBrands,
  listAdminCategories,
  listAdminProducts,
  listProductMedia,
  listVariantMedia,
  setPrimaryProductMedia,
  setPrimaryVariantMedia,
  updateAdminProduct,
  updateAdminVariant,
  uploadProductMedia,
  uploadVariantMedia,
} from './adminCatalogApi'
import type { AdminBrand, AdminCategory, AdminProduct, AdminProductMedia, AdminVariant } from './adminCatalogApi'
import { hasPermission } from './adminShared'

const fieldClass = 'h-11 w-full rounded-sm border border-outline-variant bg-surface-white px-gutter-md text-body-md text-on-surface'
const textAreaClass = 'min-h-24 w-full rounded-sm border border-outline-variant bg-surface-white p-gutter-md text-body-md text-on-surface'
const money = (value: number) => new Intl.NumberFormat('fa-IR').format(value)

function messageOf(error: unknown) {
  if (error instanceof ApiError) return error.message
  return 'ارتباط با سرور برقرار نشد. دوباره تلاش کنید.'
}

type ProductDraft = {
  name: string; slug: string; description: string; brand: string; basePrice: string
  active: boolean; published: boolean; categories: string[]
  firstSku: string; firstVariantName: string; firstVariantPrice: string
}

const emptyDraft = (): ProductDraft => ({
  name: '', slug: '', description: '', brand: '', basePrice: '', active: true,
  published: false, categories: [], firstSku: '', firstVariantName: 'پیش‌فرض', firstVariantPrice: '',
})

export function AdminProductsPage() {
  const { user } = useAuth()
  const canViewCategories = hasPermission(user, 'catalog.view_category')
  const canViewBrands = hasPermission(user, 'catalog.view_brand')
  const canAddProduct = hasPermission(user, 'catalog.add_product')
  const canChangeProduct = hasPermission(user, 'catalog.change_product')
  const canAddVariant = hasPermission(user, 'catalog.add_productvariant')
  const canChangeVariant = hasPermission(user, 'catalog.change_productvariant')
  const canViewProductMedia = hasPermission(user, 'catalog.view_productmedia')
  const canAddProductMedia = hasPermission(user, 'catalog.add_productmedia')
  const canViewVariantMedia = hasPermission(user, 'catalog.view_variantmedia')
  const canAddVariantMedia = hasPermission(user, 'catalog.add_variantmedia')
  const canSetPrimaryMedia = hasPermission(user, 'catalog.change_productmedia')
    && hasPermission(user, 'catalog.change_variantmedia')
  const canCreateProduct = canAddProduct && canViewCategories
  const canEditProduct = canChangeProduct && canViewCategories && canViewBrands
  const [products, setProducts] = useState<AdminProduct[]>([])
  const [categories, setCategories] = useState<AdminCategory[]>([])
  const [brands, setBrands] = useState<AdminBrand[]>([])
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [productError, setProductError] = useState('')
  const [mediaLoading, setMediaLoading] = useState(false)
  const [mediaError, setMediaError] = useState('')
  const [variantMediaLoading, setVariantMediaLoading] = useState(false)
  const [variantMediaError, setVariantMediaError] = useState('')
  const productMediaRequest = useRef(0)
  const variantMediaRequest = useRef(0)
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState('all')
  const [editing, setEditing] = useState<AdminProduct | null>(null)
  const [editorOpen, setEditorOpen] = useState(false)
  const [draft, setDraft] = useState<ProductDraft>(emptyDraft)
  const [variantProduct, setVariantProduct] = useState<AdminProduct | null>(null)
  const [variantRows, setVariantRows] = useState<AdminVariant[]>([])
  const [selectedMediaVariantId, setSelectedMediaVariantId] = useState('')
  const [variantMedia, setVariantMedia] = useState<AdminProductMedia[]>([])
  const [variantDraft, setVariantDraft] = useState({ sku: '', name: '', price: '' })
  const [editingVariantId, setEditingVariantId] = useState<string | null>(null)
  const [media, setMedia] = useState<AdminProductMedia[]>([])
  const [mediaFile, setMediaFile] = useState<File | null>(null)


  const reload = useCallback(async () => {
    setLoading(true)
    setError('')
    setProductError('')

    try {
      const [productResult, categoryResult, brandResult] = await Promise.allSettled([
        listAdminProducts(),
        canViewCategories ? listAdminCategories() : Promise.resolve([] as AdminCategory[]),
        canViewBrands ? listAdminBrands() : Promise.resolve([] as AdminBrand[]),
      ])
      if (productResult.status === 'rejected') {
        setProductError(messageOf(productResult.reason))
        throw productResult.reason
      }
      setProducts(productResult.value)
      setCategories(categoryResult.status === 'fulfilled' ? categoryResult.value : [])
      setBrands(brandResult.status === 'fulfilled' ? brandResult.value : [])
      const lookupErrors = [categoryResult, brandResult]
        .filter((result) => result.status === 'rejected')
        .map((result) => result.status === 'rejected' ? messageOf(result.reason) : '')
      setError(lookupErrors.join(' '))
    } catch (cause) {
      setError(messageOf(cause))
    } finally {
      setLoading(false)
    }
  }, [canViewCategories, canViewBrands])

  useEffect(() => {
  queueMicrotask(() => {
    void reload()
  })
}, [reload])

  const filtered = useMemo(() => products.filter((product) => {
    const term = query.trim().toLocaleLowerCase()
    const matchesText = !term || product.name.toLocaleLowerCase().includes(term)
      || product.slug.toLocaleLowerCase().includes(term)
      || product.variants.some((variant) => variant.sku.toLocaleLowerCase().includes(term))
    const matchesStatus = status === 'all' || (status === 'active' ? product.is_active : !product.is_active)
    return matchesText && matchesStatus
  }), [products, query, status])


  const stats = useMemo(() => ({
    total: products.length,
    active: products.filter((product) => product.is_active).length,
    published: products.filter((product) => product.is_published).length,
    inactive: products.filter((product) => !product.is_active).length,
  }), [products])


  function openCreate() {
    productMediaRequest.current += 1
    setError('')
    setEditing(null)
    setEditorOpen(true)
    setDraft(emptyDraft())
    setMedia([])
    setMediaError('')
    setMediaLoading(false)
  }

  async function openEdit(product: AdminProduct) {
    const requestId = ++productMediaRequest.current
    setError('')
    setEditing(product)
    setEditorOpen(true)
    setDraft({
      name: product.name, slug: product.slug, description: product.description,
      brand: product.brand?.id ?? '', basePrice: String(product.base_price_toman),
      active: product.is_active, published: product.is_published,
      categories: product.categories.map((category) => category.id),
      firstSku: '', firstVariantName: '', firstVariantPrice: '',
    })
    setMedia([])
    setMediaError('')
    setMediaLoading(canViewProductMedia)
    if (canViewProductMedia) {
      try {
        const rows = await listProductMedia(product.id)
        if (requestId === productMediaRequest.current) setMedia(rows)
      } catch (cause) {
        if (requestId === productMediaRequest.current) setMediaError(messageOf(cause))
      } finally {
        if (requestId === productMediaRequest.current) setMediaLoading(false)
      }
    }
  }

  async function saveProduct(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const common = {
        name: draft.name.trim(), slug: draft.slug.trim(), description: draft.description,
        brand: draft.brand || null, base_price_toman: Number(draft.basePrice),
        is_active: draft.active, is_published: draft.published, categories: draft.categories,
      }
      if (editing) {
        await updateAdminProduct(editing.id, common)
      } else {
        await createAdminProduct({
          ...common,
          first_variant: {
            sku: draft.firstSku.trim(), name: draft.firstVariantName.trim(),
            price_override_toman: draft.firstVariantPrice.trim() ? Number(draft.firstVariantPrice) : null,
          },
        })
      }
      setEditing(null)
      setEditorOpen(false)
      await reload()
    } catch (cause) { setError(messageOf(cause)) }
    finally { setBusy(false) }
  }

  async function deactivateProduct(product: AdminProduct) {
    if (!window.confirm(`محصول «${product.name}» غیرفعال شود؟`)) return
    setBusy(true)
    setError('')
    try { await deactivateAdminProduct(product.id); await reload() }
    catch (cause) { setError(messageOf(cause)) }
    finally { setBusy(false) }
  }

  async function loadVariantMedia(variantId: string) {
    const requestId = ++variantMediaRequest.current
    setVariantMedia([])
    setVariantMediaError('')
    if (!variantId || !canViewVariantMedia) {
      setVariantMediaLoading(false)
      return
    }
    setVariantMediaLoading(true)
    try {
      const rows = await listVariantMedia(variantId)
      if (requestId === variantMediaRequest.current) setVariantMedia(rows)
    } catch (cause) {
      if (requestId === variantMediaRequest.current) setVariantMediaError(messageOf(cause))
    } finally {
      if (requestId === variantMediaRequest.current) setVariantMediaLoading(false)
    }
  }

  async function openVariants(product: AdminProduct) {
    setError('')
    setVariantProduct(product)
    setVariantRows(product.variants)
    const firstVariantId = product.variants[0]?.id ?? ''
    setSelectedMediaVariantId(firstVariantId)
    await loadVariantMedia(firstVariantId)
    setEditingVariantId(null)
    setVariantDraft({ sku: '', name: '', price: '' })
  }

  async function saveVariant(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!variantProduct) return
    setBusy(true)
    setError('')
    try {
      const price = variantDraft.price.trim() ? Number(variantDraft.price) : null
      if (editingVariantId) {
        await updateAdminVariant(editingVariantId, { name: variantDraft.name.trim(), price_override_toman: price })
      } else {
        await createAdminVariant(variantProduct.id, { sku: variantDraft.sku.trim(), name: variantDraft.name.trim(), price_override_toman: price })
      }
      const refreshed = await listAdminProducts()
      setProducts(refreshed)
      const updatedProduct = refreshed.find((row) => row.id === variantProduct.id)
      if (updatedProduct) { setVariantProduct(updatedProduct); setVariantRows(updatedProduct.variants) }
      setEditingVariantId(null)
      setVariantDraft({ sku: '', name: '', price: '' })
    } catch (cause) { setError(messageOf(cause)) }
    finally { setBusy(false) }
  }

  async function turnOffVariant(variant: AdminVariant) {
    if (!window.confirm(`مدل «${variant.sku}» غیرفعال شود؟`)) return
    setBusy(true)
    setError('')
    try {
      await deactivateAdminVariant(variant.id)
      const refreshed = await listAdminProducts()
      setProducts(refreshed)
      const updatedProduct = refreshed.find((row) => row.id === variantProduct?.id)
      if (updatedProduct) { setVariantProduct(updatedProduct); setVariantRows(updatedProduct.variants) }
    } catch (cause) { setError(messageOf(cause)) }
    finally { setBusy(false) }
  }

  async function uploadMedia() {
    if (!editing || !mediaFile || !canAddProductMedia || !canViewProductMedia) return
    setBusy(true)
    setError('')
    setMediaError('')
    try {
      await uploadProductMedia(editing.id, mediaFile, draft.name, media.length)
      setMedia(await listProductMedia(editing.id))
      setMediaFile(null)
    } catch (cause) { setError(messageOf(cause)) }
    finally { setBusy(false) }
  }


  async function choosePrimary(item: AdminProductMedia) {
    if (!editing || !canSetPrimaryMedia || !canViewProductMedia) return
    setBusy(true)
    setError('')
    setMediaError('')
    setVariantMediaError('')
    try {
      await setPrimaryProductMedia(editing.id, item.id)
      const productMedia = await listProductMedia(editing.id)
      const variantMediaLists = canViewVariantMedia
        ? await Promise.all(variantRows.map((variant) => listVariantMedia(variant.id)))
        : []
      setMedia(productMedia)
      const selectedIndex = variantRows.findIndex(
        (variant) => variant.id === selectedMediaVariantId,
      )
      setVariantMedia(selectedIndex >= 0 ? variantMediaLists[selectedIndex] ?? [] : [])
    } catch (cause) {
      setError(messageOf(cause))
    } finally {
      setBusy(false)
    }
  }

  async function uploadVariantImage() {
    if (!selectedMediaVariantId || !mediaFile || !canAddVariantMedia || !canViewVariantMedia) return
    setBusy(true)
    setError('')
    setVariantMediaError('')
    try {
      await uploadVariantMedia(
        selectedMediaVariantId,
        mediaFile,
        variantRows.find((row) => row.id === selectedMediaVariantId)?.name ?? '',
        variantMedia.length,
      )
      setVariantMedia(await listVariantMedia(selectedMediaVariantId))
      setMediaFile(null)
    } catch (cause) {
      setError(messageOf(cause))
    } finally {
      setBusy(false)
    }
  }

  async function chooseVariantPrimary(item: AdminProductMedia) {
    if (!selectedMediaVariantId || !variantProduct || !canSetPrimaryMedia || !canViewVariantMedia) return
    setBusy(true)
    setError('')
    setMediaError('')
    setVariantMediaError('')
    try {
      await setPrimaryVariantMedia(selectedMediaVariantId, item.id)
      const productMedia = canViewProductMedia ? await listProductMedia(variantProduct.id) : []
      const variantMediaLists = await Promise.all(variantRows.map((variant) => listVariantMedia(variant.id)))
      setMedia(productMedia)
      const selectedIndex = variantRows.findIndex(
        (variant) => variant.id === selectedMediaVariantId,
      )
      setVariantMedia(selectedIndex >= 0 ? variantMediaLists[selectedIndex] ?? [] : [])
    } catch (cause) {
      setError(messageOf(cause))
    } finally {
      setBusy(false)
    }
  }


  return (
    <section dir="rtl" className="flex flex-col gap-gutter-lg">

  <div className="flex flex-col gap-5">
    <AdminPageHeader
      eyebrow="مدیریت کاتالوگ"
      title="محصولات"
      description="مدیریت محصولات، مدل‌ها، قیمت‌ها و تصاویر فروشگاه"
      actions={
        <>
          <Button
            variant="secondary"
            leadingIcon={<RefreshCw size={16} />}
            onClick={() => void reload()}
            disabled={loading || busy}
          >
            به‌روزرسانی
          </Button>
          {canCreateProduct && (
            <Button leadingIcon={<Plus size={16} />} onClick={openCreate}>
              افزودن محصول
            </Button>
          )}
        </>
      }
    />

    {error && (
      <p role="alert" className="border border-error/40 bg-error/5 p-4 text-body-sm text-error">
        {error}
      </p>
    )}

    <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
      {[
        { label: 'کل محصولات', value: stats.total, icon: Package },
        { label: 'محصولات فعال', value: stats.active, icon: Power },
        { label: 'منتشرشده', value: stats.published, icon: ImagePlus },
        { label: 'غیرفعال', value: stats.inactive, icon: X },
      ].map((item) => {
        const Icon = item.icon

        return (
          <div key={item.label} className="admin-card">
            <div className="flex items-center justify-between gap-2">
              <span className="text-body-sm text-on-surface-muted">
                {item.label}
              </span>
              <Icon size={18} className="text-on-surface-muted" />
            </div>
            <p className="mt-4 text-2xl font-semibold tabular-nums">
              {money(item.value)}
            </p>
          </div>
        )
      })}
    </div>

    <div className="admin-card flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="admin-card-title">فهرست محصولات</h2>
        <span className="text-body-xs text-on-surface-muted">
          {money(filtered.length)} محصول
        </span>
      </div>

      <div className="flex flex-col gap-3 sm:flex-row">
        <label className="relative min-w-0 flex-1">
          <Search
            size={17}
            className="absolute right-3 top-1/2 -translate-y-1/2 text-on-surface-muted"
          />
          <input
            className={`${fieldClass} pe-10`}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="جستجوی نام محصول، شناسه یا SKU"
            aria-label="جستجوی محصولات"
          />
        </label>

        <select
          className={`${fieldClass} sm:w-48`}
          value={status}
          onChange={(event) => setStatus(event.target.value)}
          aria-label="فیلتر وضعیت محصول"
        >
          <option value="all">همه محصولات</option>
          <option value="active">محصولات فعال</option>
          <option value="inactive">محصولات غیرفعال</option>
        </select>
      </div>
    </div>
  </div>


      <div className="admin-card overflow-hidden !p-0">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[950px] text-right text-body-sm">
            <thead className="bg-surface-container text-on-surface-muted">
              <tr>
                <th className="px-5 py-4 font-medium">محصول</th>
                <th className="px-4 py-4 font-medium">دسته‌بندی</th>
                <th className="px-4 py-4 font-medium">برند</th>
                <th className="px-4 py-4 font-medium">قیمت پایه</th>
                <th className="px-4 py-4 text-center font-medium">مدل‌ها</th>
                <th className="px-4 py-4 font-medium">وضعیت</th>
                <th className="px-5 py-4 font-medium">عملیات</th>
              </tr>
            </thead>

            <tbody className="divide-y divide-outline-variant">
              {loading ? (
                <tr>
                  <td colSpan={7} className="px-5 py-14 text-center text-on-surface-muted">
                    در حال دریافت محصولات…
                  </td>
                </tr>
              ) : productError ? (
                <tr><td colSpan={7} className="px-5 py-14 text-center text-error">{productError}</td></tr>
              ) : filtered.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-5 py-14 text-center">
                    <Package size={28} className="mx-auto mb-3 text-on-surface-muted" />
                    <p className="font-medium text-on-surface">محصولی پیدا نشد.</p>
                    <p className="mt-1 text-body-xs text-on-surface-muted">
                      عبارت جستجو یا فیلتر وضعیت را تغییر دهید.
                    </p>
                  </td>
                </tr>
              ) : (
                filtered.map((product) => (
                  <tr
                    key={product.id}
                    className="transition-colors hover:bg-surface-container/60"
                  >
                    <td className="px-5 py-4">
                      <div className="font-medium text-on-surface">
                        {product.name}
                      </div>
                      <div dir="ltr" className="mt-1 text-right text-body-xs text-on-surface-muted">
                        {product.slug}
                      </div>
                    </td>

                    <td className="px-4 py-4">
                      <div className="flex max-w-48 flex-wrap gap-1">
                        {product.categories.length > 0
                          ? product.categories.map((item) => (
                              <span
                                key={item.id}
                                className="rounded-sm bg-surface-container px-2 py-1 text-body-xs"
                              >
                                {item.name}
                              </span>
                            ))
                          : <span className="text-on-surface-muted">—</span>}
                      </div>
                    </td>

                    <td className="px-4 py-4 text-on-surface-muted">
                      {product.brand?.name ?? '—'}
                    </td>

                    <td className="whitespace-nowrap px-4 py-4 font-medium tabular-nums">
                      {money(product.base_price_toman)}
                      <span className="ms-1 text-body-xs font-normal text-on-surface-muted">
                        تومان
                      </span>
                    </td>

                    <td className="px-4 py-4 text-center">
                      <span className="inline-flex min-w-8 items-center justify-center rounded-sm bg-surface-container px-2 py-1 font-medium tabular-nums">
                        {money(product.variants.length)}
                      </span>
                    </td>

                    <td className="px-4 py-4">
                      <div className="flex flex-col items-start gap-1">
                        <Badge variant={product.is_active ? 'sage' : 'outline'}>
                          {product.is_active ? 'فعال' : 'غیرفعال'}
                        </Badge>
                        <Badge variant={product.is_published ? 'rose' : 'outline'}>
                          {product.is_published ? 'منتشرشده' : 'منتشرنشده'}
                        </Badge>
                      </div>
                    </td>

                    <td className="px-5 py-4">
                      <div className="flex items-center gap-1 whitespace-nowrap">
                        {canEditProduct && (
                          <Button
                            size="sm"
                            variant="ghost"
                            leadingIcon={<Pencil size={14} />}
                            onClick={() => void openEdit(product)}
                          >
                            ویرایش
                          </Button>
                        )}

                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => void openVariants(product)}
                        >
                          مدل‌ها
                        </Button>

                        {canChangeProduct && product.is_active && (
                          <Button
                            size="sm"
                            variant="ghost"
                            leadingIcon={<Power size={14} />}
                            onClick={() => void deactivateProduct(product)}
                          >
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
      </div>


      <Modal open={editorOpen} onClose={() => { productMediaRequest.current += 1; setEditorOpen(false) }} title={editing ? 'ویرایش محصول' : 'محصول جدید'} description="اطلاعات محصول را ذخیره کنید." size="lg">
        <form className="flex flex-col gap-gutter-md" onSubmit={(event) => void saveProduct(event)}>
          {error && <p role="alert" className="text-body-sm text-error">{error}</p>}
          <div className="grid gap-gutter-md sm:grid-cols-2">
            <Input label="نام محصول" required value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} />
            <Input label="Slug" required dir="ltr" value={draft.slug} onChange={(event) => setDraft({ ...draft, slug: event.target.value })} />
            <Input label="قیمت پایه (تومان)" required inputMode="numeric" type="number" min="0" value={draft.basePrice} onChange={(event) => setDraft({ ...draft, basePrice: event.target.value })} />
            <label className="flex flex-col gap-gutter-xs"><span className="font-label text-label-md">برند</span><select className={fieldClass} value={draft.brand} onChange={(event) => setDraft({ ...draft, brand: event.target.value })}><option value="">بدون برند</option>{brands.map((brand) => <option key={brand.id} value={brand.id}>{brand.name}</option>)}</select></label>
          </div>
          <label className="flex flex-col gap-gutter-xs"><span className="font-label text-label-md">توضیحات</span><textarea className={textAreaClass} value={draft.description} onChange={(event) => setDraft({ ...draft, description: event.target.value })} /></label>
          <label className="flex flex-col gap-gutter-xs"><span className="font-label text-label-md">دسته‌بندی‌ها</span><select multiple required className={`${fieldClass} h-32 py-2`} value={draft.categories} onChange={(event) => setDraft({ ...draft, categories: Array.from(event.target.selectedOptions, (option) => option.value) })}>{categories.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}</select><span className="text-body-xs text-on-surface-muted">برای انتخاب چند مورد، Ctrl را نگه دارید.</span></label>
          {!editing && <fieldset className="grid gap-gutter-md border border-outline-variant p-gutter-md sm:grid-cols-3"><legend className="px-1 font-label text-label-md">اولین مدل محصول (الزامی)</legend><Input label="SKU" required dir="ltr" value={draft.firstSku} onChange={(event) => setDraft({ ...draft, firstSku: event.target.value })} /><Input label="نام مدل" required value={draft.firstVariantName} onChange={(event) => setDraft({ ...draft, firstVariantName: event.target.value })} /><Input label="قیمت جایگزین" type="number" min="0" inputMode="numeric" value={draft.firstVariantPrice} onChange={(event) => setDraft({ ...draft, firstVariantPrice: event.target.value })} /></fieldset>}
          <div className="flex flex-wrap gap-gutter-lg"><label className="flex items-center gap-2"><input type="checkbox" checked={draft.active} onChange={(event) => setDraft({ ...draft, active: event.target.checked })} />فعال</label><label className="flex items-center gap-2"><input type="checkbox" checked={draft.published} onChange={(event) => setDraft({ ...draft, published: event.target.checked })} />منتشرشده</label></div>
          {editing && canViewProductMedia && (
            <section className="border-t border-outline-variant pt-gutter-md">
              <h3 className="font-label text-title-sm">تصاویر محصول</h3>
              <p className="mt-1 text-body-xs text-on-surface-muted">حذف تصویر در API مدیریتی فعلی پشتیبانی نمی‌شود.</p>
              {canAddProductMedia && (
                <div className="mt-gutter-sm flex flex-wrap items-end gap-gutter-sm">
                  <label className="flex-1 text-body-sm">انتخاب تصویر<input className="mt-1 block w-full text-body-sm" type="file" accept="image/*" onChange={(event) => setMediaFile(event.target.files?.[0] ?? null)} /></label>
                  <Button type="button" size="sm" disabled={!mediaFile || busy} onClick={() => void uploadMedia()} leadingIcon={<ImagePlus size={15} />}>بارگذاری</Button>
                </div>
              )}
              {mediaError && <p role="alert" className="mt-2 text-body-sm text-error">{mediaError}</p>}
              {mediaLoading
                ? <p role="status" className="mt-gutter-md text-body-sm text-on-surface-muted">در حال دریافت تصاویر محصول…</p>
                : mediaError
                  ? null
                  : media.length === 0
                    ? <p className="mt-gutter-md text-body-sm text-on-surface-muted">تصویری برای محصول ثبت نشده است.</p>
                    : <div className="mt-gutter-md grid grid-cols-2 gap-gutter-sm sm:grid-cols-4">{media.map((item) => <div key={item.id} className="border border-outline-variant p-1"><img src={item.image_url} alt={item.alt_text || draft.name} className="aspect-square w-full object-cover" />{item.is_primary ? <Badge className="mt-1" variant="sage">تصویر اصلی</Badge> : canSetPrimaryMedia && <Button type="button" size="sm" variant="ghost" className="mt-1 w-full" onClick={() => void choosePrimary(item)}>انتخاب به‌عنوان اصلی</Button>}</div>)}</div>}
            </section>
          )}
          {editing && !canViewProductMedia && <p className="text-body-xs text-on-surface-muted">مجوز مشاهده تصاویر محصول را ندارید.</p>}
          <div className="flex justify-end gap-gutter-sm border-t border-outline-variant pt-gutter-md"><Button type="button" variant="secondary" onClick={() => setEditorOpen(false)}>انصراف</Button><Button type="submit" isLoading={busy}>{editing ? 'ذخیره تغییرات' : 'ایجاد محصول'}</Button></div>
        </form>
      </Modal>

      <Modal open={variantProduct !== null} onClose={() => { variantMediaRequest.current += 1; setVariantProduct(null) }} title={`مدل‌های محصول${variantProduct ? `: ${variantProduct.name}` : ''}`} size="lg">
        <div className="flex flex-col gap-gutter-md">
          {error && <p role="alert" className="text-body-sm text-error">{error}</p>}
          <div className="overflow-x-auto"><table className="w-full text-right text-body-sm"><thead><tr className="border-b border-outline-variant"><th className="p-2">SKU</th><th className="p-2">نام مدل</th><th className="p-2">قیمت مؤثر</th><th className="p-2">وضعیت</th><th className="p-2">عملیات</th></tr></thead><tbody>{variantRows.map((variant) => <tr key={variant.id} className="border-b border-outline-variant"><td dir="ltr" className="p-2">{variant.sku}</td><td className="p-2">{variant.name}</td><td className="p-2">{formatToman(variant.effective_price_toman)}</td><td className="p-2">{variant.is_active ? 'فعال' : 'غیرفعال'}</td><td className="p-2"><div className="flex gap-1">{canChangeVariant && <><Button size="sm" variant="ghost" onClick={() => { setEditingVariantId(variant.id); setVariantDraft({ sku: variant.sku, name: variant.name, price: variant.price_override_toman == null ? '' : String(variant.price_override_toman) }) }}>ویرایش</Button>{variant.is_active && <Button size="sm" variant="ghost" onClick={() => void turnOffVariant(variant)}>غیرفعال</Button>}</>}</div></td></tr>)}</tbody></table></div>
          {(canAddVariant || (editingVariantId !== null && canChangeVariant)) && <form onSubmit={(event) => void saveVariant(event)} className="grid gap-gutter-sm border-t border-outline-variant pt-gutter-md sm:grid-cols-3"><Input label="SKU" dir="ltr" required={!editingVariantId} disabled={!!editingVariantId} value={variantDraft.sku} onChange={(event) => setVariantDraft({ ...variantDraft, sku: event.target.value })} /><Input label="نام مدل" required value={variantDraft.name} onChange={(event) => setVariantDraft({ ...variantDraft, name: event.target.value })} /><Input label="قیمت جایگزین" type="number" min="0" value={variantDraft.price} onChange={(event) => setVariantDraft({ ...variantDraft, price: event.target.value })} /><div className="flex gap-2 sm:col-span-3"><Button type="submit" size="sm" isLoading={busy}>{editingVariantId ? 'ذخیره مدل' : 'افزودن مدل'}</Button>{editingVariantId && <Button type="button" size="sm" variant="secondary" onClick={() => { setEditingVariantId(null); setVariantDraft({ sku: '', name: '', price: '' }) }}><X size={14} /> لغو ویرایش</Button>}</div></form>}
          {canViewVariantMedia ? (
            <section className="border-t border-outline-variant pt-gutter-md">
              <h3 className="font-label text-title-sm">تصاویر مدل انتخاب‌شده</h3>
              <p className="mt-1 text-body-xs text-on-surface-muted">حذف تصویر مدل در API مدیریتی فعلی پشتیبانی نمی‌شود.</p>
              {variantRows.length > 0 ? (
                <select className={`${fieldClass} mt-gutter-sm`} value={selectedMediaVariantId} onChange={(event) => { const id = event.target.value; setSelectedMediaVariantId(id); void loadVariantMedia(id) }}>
                  {variantRows.map((variant) => <option key={variant.id} value={variant.id}>{variant.sku} — {variant.name}</option>)}
                </select>
              ) : <p className="mt-2 text-body-sm text-on-surface-muted">برای این محصول مدلی ثبت نشده است.</p>}
              {canAddVariantMedia && variantRows.length > 0 && (
                <div className="mt-gutter-sm flex flex-wrap items-end gap-gutter-sm"><label className="flex-1 text-body-sm">انتخاب تصویر<input className="mt-1 block w-full text-body-sm" type="file" accept="image/*" onChange={(event) => setMediaFile(event.target.files?.[0] ?? null)} /></label><Button type="button" size="sm" disabled={!mediaFile || !selectedMediaVariantId || busy} onClick={() => void uploadVariantImage()} leadingIcon={<ImagePlus size={15} />}>بارگذاری تصویر مدل</Button></div>
              )}
              {variantMediaError && <p role="alert" className="mt-2 text-body-sm text-error">{variantMediaError}</p>}
              {variantMediaLoading
                ? <p role="status" className="mt-gutter-md text-body-sm text-on-surface-muted">در حال دریافت تصاویر مدل…</p>
                : variantMediaError
                  ? null
                  : variantMedia.length === 0
                    ? <p className="mt-gutter-md text-body-sm text-on-surface-muted">تصویری برای این مدل ثبت نشده است.</p>
                    : <div className="mt-gutter-md grid grid-cols-2 gap-gutter-sm sm:grid-cols-4">{variantMedia.map((item) => <div key={item.id} className="border border-outline-variant p-1"><img src={item.image_url} alt={item.alt_text || variantProduct?.name || ''} className="aspect-square w-full object-cover" />{item.is_primary ? <Badge className="mt-1" variant="sage">تصویر اصلی</Badge> : canSetPrimaryMedia && <Button type="button" size="sm" variant="ghost" className="mt-1 w-full" onClick={() => void chooseVariantPrimary(item)}>انتخاب به‌عنوان اصلی</Button>}</div>)}</div>}
            </section>
          ) : <p className="text-body-xs text-on-surface-muted">مجوز مشاهده تصاویر مدل را ندارید.</p>}
          <p className="text-body-xs text-on-surface-muted">SKU پس از ایجاد قابل تغییر نیست و آخرین مدل فعال محصول را نمی‌توان غیرفعال کرد. انتخاب تصویر اصلی بین تصاویر محصول و تمام مدل‌ها مشترک است.</p>
        </div>
      </Modal>
    </section>
  )
}
