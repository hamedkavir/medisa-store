import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router'
import { MapPin, PencilLine, Plus, Star, Trash2 } from 'lucide-react'
import { api, apiList } from '@/shared/lib/api'
import { useAuth } from '@/features/auth/useAuth'
import { Button } from '@/shared/ui/Button'
import { Icon } from '@/shared/ui/Icon'

type Province = { id: number; name: string }
type City = { id: number; name: string }
type Address = {
  id: number
  title: string | null
  recipient_first_name: string
  recipient_last_name: string
  recipient_phone: string
  city: City
  province: Province
  district: string
  street: string
  alley: string
  plaque: string
  unit: string
  postal_code: string
  additional_info: string
  is_default: boolean
}
type FormData = {
  title: string
  recipient_first_name: string
  recipient_last_name: string
  recipient_phone: string
  province_id: string
  city_id: string
  district: string
  street: string
  alley: string
  plaque: string
  unit: string
  postal_code: string
  additional_info: string
}

const blank: FormData = {
  title: '',
  recipient_first_name: '',
  recipient_last_name: '',
  recipient_phone: '',
  province_id: '',
  city_id: '',
  district: '',
  street: '',
  alley: '',
  plaque: '',
  unit: '',
  postal_code: '',
  additional_info: '',
}

const fields: ReadonlyArray<{ key: keyof FormData; label: string; required?: boolean; full?: boolean }> = [
  { key: 'title', label: 'عنوان نشانی' },
  { key: 'recipient_first_name', label: 'نام گیرنده', required: true },
  { key: 'recipient_last_name', label: 'نام خانوادگی', required: true },
  { key: 'recipient_phone', label: 'شماره تماس' },
  { key: 'district', label: 'منطقه یا محله' },
  { key: 'street', label: 'خیابان', required: true, full: true },
  { key: 'alley', label: 'کوچه' },
  { key: 'plaque', label: 'پلاک', required: true },
  { key: 'unit', label: 'واحد' },
  { key: 'postal_code', label: 'کد پستی ده‌رقمی', required: true },
  { key: 'additional_info', label: 'توضیحات تکمیلی', full: true },
]

const fieldClasses = 'h-11 w-full rounded-sm border border-outline-variant bg-surface-white px-gutter-sm font-body text-body-sm text-on-surface outline-none transition-colors placeholder:text-on-surface-muted focus:border-primary focus-visible:ring-2 focus-visible:ring-primary/30 disabled:cursor-not-allowed disabled:bg-surface-container'

function addressTitle(address: Address) {
  return address.title || `${address.recipient_first_name} ${address.recipient_last_name}`
}

function addressLines(address: Address) {
  return [
    address.province.name,
    address.city.name,
    address.district,
    address.street,
    address.alley ? `کوچه ${address.alley}` : '',
    address.plaque ? `پلاک ${address.plaque}` : '',
    address.unit ? `واحد ${address.unit}` : '',
  ].filter(Boolean).join('، ')
}

export function AddressesPage() {
  const { isAuthenticated, isLoading } = useAuth()
  const [addresses, setAddresses] = useState<Address[]>([])
  const [provinces, setProvinces] = useState<Province[]>([])
  const [cities, setCities] = useState<City[]>([])
  const [form, setForm] = useState<FormData>(blank)
  const [editingId, setEditingId] = useState<number | null>(null)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)

  const load = useCallback(async (showLoading = true) => {
    if (showLoading) setLoading(true)
    try {
      setAddresses(await apiList<Address>('/account/addresses/'))
      setError('')
    } catch {
      setError('دریافت نشانی‌ها انجام نشد.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void apiList<Province>('/locations/provinces/')
      .then(setProvinces)
      .catch(() => setError('دریافت فهرست استان‌ها انجام نشد.'))
  }, [])

  useEffect(() => {
    if (isLoading || !isAuthenticated) return
    let active = true
    apiList<Address>('/account/addresses/')
      .then((data) => {
        if (active) {
          setAddresses(data)
          setError('')
          setLoading(false)
        }
      })
      .catch(() => {
        if (active) {
          setError('دریافت نشانی‌ها انجام نشد.')
          setLoading(false)
        }
      })
    return () => { active = false }
  }, [isAuthenticated, isLoading])

  useEffect(() => {
    if (!form.province_id) return
    void apiList<City>(`/locations/cities/?province_id=${form.province_id}`)
      .then(setCities)
      .catch(() => setCities([]))
  }, [form.province_id])

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setMessage('')
    setSaving(true)
    const payload = {
      ...form,
      city_id: Number(form.city_id),
      province_id: Number(form.province_id),
    }

    try {
      await api(editingId ? `/account/addresses/${editingId}/` : '/account/addresses/', {
        method: editingId ? 'PATCH' : 'POST',
        guest: false,
        body: payload,
      })
      setForm(blank)
      setEditingId(null)
      setMessage('نشانی ذخیره شد.')
      await load(false)
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'ذخیره نشانی انجام نشد.')
    } finally {
      setSaving(false)
    }
  }

  async function setDefault(id: number) {
    setError('')
    setMessage('')
    try {
      await api(`/account/addresses/${id}/set-default/`, {
        method: 'POST',
        guest: false,
        body: {},
      })
      await load(false)
      setMessage('نشانی پیش‌فرض تغییر کرد.')
    } catch {
      setError('تغییر نشانی پیش‌فرض انجام نشد.')
    }
  }

  async function remove(id: number) {
    if (!window.confirm('آیا از حذف این نشانی مطمئن هستید؟')) return
    setError('')
    setMessage('')
    try {
      await api(`/account/addresses/${id}/`, { method: 'DELETE', guest: false })
      await load(false)
      setMessage('نشانی با موفقیت حذف شد.')
    } catch {
      setError('حذف نشانی انجام نشد.')
    }
  }

  function edit(address: Address) {
    setEditingId(address.id)
    setForm({
      title: address.title ?? '',
      recipient_first_name: address.recipient_first_name,
      recipient_last_name: address.recipient_last_name,
      recipient_phone: address.recipient_phone,
      province_id: String(address.province.id),
      city_id: String(address.city.id),
      district: address.district,
      street: address.street,
      alley: address.alley,
      plaque: address.plaque,
      unit: address.unit,
      postal_code: address.postal_code,
      additional_info: address.additional_info,
    })
    document.getElementById('address-form-title')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  function updateField(key: keyof FormData, value: string) {
    setForm((current) => ({ ...current, [key]: value, ...(key === 'province_id' ? { city_id: '' } : {}) }))
    if (key === 'province_id') setCities([])
  }

  if (!isLoading && !isAuthenticated) {
    return (
      <section className="container-editorial page-shell max-w-5xl">
        <span className="eyebrow">ACCOUNT / ADDRESSES</span>
        <h1 className="editorial-title mt-gutter-sm text-display-lg-mobile text-on-surface lg:text-display-lg">نشانی‌ها</h1>
        <p className="mt-gutter-md font-body text-body-md text-on-surface-muted">برای مدیریت نشانی‌های تحویل وارد حساب شوید.</p>
        <Link className="link-editorial mt-gutter-md inline-flex text-on-surface" to="/login">ورود به حساب</Link>
      </section>
    )
  }

  return (
    <section className="container-editorial page-shell max-w-6xl">
      <nav aria-label="مسیر صفحه" className="breadcrumb">
        <Link to="/">خانه</Link><span aria-hidden="true">/</span><Link to="/account">حساب کاربری</Link><span aria-hidden="true">/</span><span className="text-on-surface">نشانی‌ها</span>
      </nav>
      <header className="page-header mt-gutter-md flex flex-col gap-gutter-xs">
        <span className="eyebrow">ACCOUNT / ADDRESSES</span>
        <h1 className="editorial-title text-display-lg-mobile text-on-surface lg:text-display-lg">نشانی‌های من</h1>
        <p className="max-w-prose font-body text-body-md text-on-surface-muted">نشانی‌های ذخیره‌شده برای تحویل سفارش‌ها را مدیریت کنید.</p>
      </header>

      {error ? <p role="alert" className="mt-gutter-md border border-error/25 bg-error-container p-gutter-sm font-body text-body-sm text-error">{error}</p> : null}
      {message ? <p role="status" className="mt-gutter-sm border border-soft-sage/40 bg-soft-sage-tint p-gutter-sm font-body text-body-sm text-soft-sage-deep">{message}</p> : null}

      <div className="mt-gutter-lg grid items-start gap-gutter-lg lg:grid-cols-[minmax(0,1.05fr)_minmax(20rem,0.95fr)]">
        <section aria-labelledby="saved-addresses-title" className="min-w-0">
          <div className="mb-gutter-sm flex items-center justify-between gap-gutter-sm">
            <h2 id="saved-addresses-title" className="font-title text-title-lg text-on-surface">نشانی‌های ذخیره‌شده</h2>
            <span className="font-body text-label-sm text-on-surface-muted">{addresses.length.toLocaleString('fa-IR')} نشانی</span>
          </div>

          {loading ? (
            <div role="status" className="space-y-gutter-sm">
              <span className="sr-only">در حال دریافت نشانی‌ها…</span>
              {[0, 1].map((item) => <div key={item} className="h-32 animate-pulse rounded-sm bg-surface-container" />)}
            </div>
          ) : addresses.length === 0 ? (
            <div className="flex min-h-48 flex-col items-center justify-center gap-gutter-sm rounded-sm border border-dashed border-outline-variant bg-surface-white p-gutter-lg text-center">
              <span className="inline-flex size-11 items-center justify-center rounded-full bg-surface-container text-on-surface-muted"><Icon icon={MapPin} size="md" /></span>
              <p className="font-title text-title-md text-on-surface">هنوز نشانی‌ای ثبت نشده است</p>
              <p className="max-w-sm font-body text-body-sm text-on-surface-muted">فرم کنار صفحه را برای ذخیره نشانی تحویل کامل کنید.</p>
            </div>
          ) : (
            <div className="flex flex-col gap-gutter-sm">
              {addresses.map((address) => (
                <article key={address.id} className="rounded-sm border border-outline-variant bg-surface-white p-gutter-md transition-colors hover:border-primary/50">
                  <div className="flex flex-wrap items-start justify-between gap-gutter-sm">
                    <div className="flex min-w-0 items-start gap-gutter-sm">
                      <span className="mt-0.5 inline-flex size-9 shrink-0 items-center justify-center bg-surface-container text-on-surface-muted"><Icon icon={MapPin} size="sm" /></span>
                      <div className="min-w-0">
                        <h3 className="font-title text-title-md text-on-surface">{addressTitle(address)}</h3>
                        <p className="mt-1 font-body text-body-sm text-on-surface-muted">{address.recipient_first_name} {address.recipient_last_name} <bdi dir="ltr">· {address.recipient_phone}</bdi></p>
                      </div>
                    </div>
                    {address.is_default ? <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-soft-sage-tint px-gutter-sm py-1 font-label text-label-sm text-soft-sage-deep"><Icon icon={Star} size={12} /> پیش‌فرض</span> : null}
                  </div>
                  <p className="mt-gutter-sm border-t border-outline-variant pt-gutter-sm font-body text-body-sm leading-6 text-on-surface-muted">{addressLines(address)}</p>
                  {address.additional_info ? <p className="mt-gutter-xs font-body text-body-sm text-on-surface-muted">توضیحات: {address.additional_info}</p> : null}
                  <div className="mt-gutter-sm flex flex-wrap gap-x-gutter-md gap-y-gutter-xs border-t border-outline-variant pt-gutter-xs">
                    <button type="button" className="inline-flex min-h-10 items-center gap-1 font-label text-label-sm text-on-surface hover:text-dusty-pink-deep focus-visible:outline-2 focus-visible:outline-primary" onClick={() => edit(address)}><Icon icon={PencilLine} size={12} /> ویرایش</button>
                    {!address.is_default ? <button type="button" className="inline-flex min-h-10 items-center gap-1 font-label text-label-sm text-on-surface hover:text-dusty-pink-deep focus-visible:outline-2 focus-visible:outline-primary" onClick={() => void setDefault(address.id)}><Icon icon={Star} size={12} /> انتخاب به‌عنوان پیش‌فرض</button> : null}
                    <button type="button" className="inline-flex min-h-10 items-center gap-1 font-label text-label-sm text-error hover:underline focus-visible:outline-2 focus-visible:outline-error" onClick={() => void remove(address.id)}><Icon icon={Trash2} size={12} /> حذف</button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>

        <form onSubmit={(event) => void save(event)} className="rounded-sm border border-outline-variant bg-surface-white p-gutter-md sm:p-gutter-lg">
          <div className="mb-gutter-md flex items-start justify-between gap-gutter-sm border-b border-outline-variant pb-gutter-sm">
            <div>
              <span className="eyebrow">DELIVERY DETAILS</span>
              <h2 id="address-form-title" className="mt-gutter-xs font-title text-title-lg text-on-surface">{editingId ? 'ویرایش نشانی' : 'افزودن نشانی'}</h2>
            </div>
            {!editingId ? <span className="inline-flex size-9 items-center justify-center bg-surface-container text-on-surface-muted"><Icon icon={Plus} size="sm" /></span> : null}
          </div>
          <div className="grid gap-x-gutter-sm gap-y-gutter-sm sm:grid-cols-2">
            {fields.map(({ key, label, required, full }) => (
              <label key={key} className={`flex min-w-0 flex-col gap-1.5 font-label text-label-sm text-on-surface ${full ? 'sm:col-span-2' : ''}`}>
                {label}{required ? <span className="sr-only"> الزامی</span> : null}
                <input required={required} value={form[key]} onChange={(event) => updateField(key, event.target.value)} className={fieldClasses} dir={key === 'recipient_phone' || key === 'postal_code' ? 'ltr' : undefined} inputMode={key === 'recipient_phone' || key === 'postal_code' ? 'numeric' : undefined} autoComplete={key === 'recipient_phone' ? 'tel' : undefined} />
              </label>
            ))}
            <label className="flex flex-col gap-1.5 font-label text-label-sm text-on-surface">استان
              <select required value={form.province_id} onChange={(event) => updateField('province_id', event.target.value)} className={fieldClasses}>
                <option value="">انتخاب استان</option>{provinces.map((province) => <option key={province.id} value={province.id}>{province.name}</option>)}
              </select>
            </label>
            <label className="flex flex-col gap-1.5 font-label text-label-sm text-on-surface">شهر
              <select required value={form.city_id} onChange={(event) => updateField('city_id', event.target.value)} disabled={!form.province_id} className={fieldClasses}>
                <option value="">انتخاب شهر</option>{cities.map((city) => <option key={city.id} value={city.id}>{city.name}</option>)}
              </select>
            </label>
          </div>
          <div className="mt-gutter-md flex flex-col gap-gutter-xs sm:flex-row">
            <Button type="submit" isLoading={saving}>{editingId ? 'ذخیره تغییرات' : 'ذخیره نشانی'}</Button>
            {editingId ? <Button type="button" variant="secondary" disabled={saving} onClick={() => { setEditingId(null); setForm(blank) }}>انصراف</Button> : null}
          </div>
        </form>
      </div>
    </section>
  )
}
