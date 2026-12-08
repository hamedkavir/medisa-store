import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { api, apiList } from '@/shared/lib/api'
import { useAuth } from '@/features/auth/useAuth'
import { Button } from '@/shared/ui/Button'

type Province = { id: number; name: string }
type City = { id: number; name: string }
type Address = { id: number; title: string | null; recipient_first_name: string; recipient_last_name: string; recipient_phone: string; city: City; province: Province; district: string; street: string; alley: string; plaque: string; unit: string; postal_code: string; additional_info: string; is_default: boolean }
type FormData = { title: string; recipient_first_name: string; recipient_last_name: string; recipient_phone: string; province_id: string; city_id: string; district: string; street: string; alley: string; plaque: string; unit: string; postal_code: string; additional_info: string }
const blank: FormData = { title: '', recipient_first_name: '', recipient_last_name: '', recipient_phone: '', province_id: '', city_id: '', district: '', street: '', alley: '', plaque: '', unit: '', postal_code: '', additional_info: '' }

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

  async function load(showLoading = true) { if (showLoading) setLoading(true); try { setAddresses(await apiList<Address>('/account/addresses/')) } catch { setError('دریافت نشانی‌ها انجام نشد.') } finally { setLoading(false) } }
  useEffect(() => { void apiList<Province>('/locations/provinces/').then(setProvinces).catch(() => setError('دریافت فهرست استان‌ها انجام نشد.')) }, [])
  useEffect(() => { if (!isLoading && isAuthenticated) void apiList<Address>('/account/addresses/').then((data) => { setAddresses(data); setLoading(false) }).catch(() => { setError('دریافت نشانی‌ها انجام نشد.'); setLoading(false) }) }, [isAuthenticated, isLoading])
  useEffect(() => { if (form.province_id) void apiList<City>(`/locations/cities/?province_id=${form.province_id}`).then(setCities).catch(() => setCities([])) }, [form.province_id])

  async function save(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError('')
    const payload = { ...form, city_id: Number(form.city_id), province_id: Number(form.province_id) }
    try { await api(editingId ? `/account/addresses/${editingId}/` : '/account/addresses/', { method: editingId ? 'PATCH' : 'POST', guest: false, body: payload }); setForm(blank); setEditingId(null); await load(false) }
    catch (failure) { setError(failure instanceof Error ? failure.message : 'ذخیره نشانی انجام نشد.') }
  }
  async function setDefault(id: number) { setError(''); setMessage(''); try { await api(`/account/addresses/${id}/set-default/`, { method: 'POST', guest: false, body: {} }); await load(false); setMessage('نشانی پیش‌فرض تغییر کرد.') } catch { setError('تغییر نشانی پیش‌فرض انجام نشد.') } }
  async function remove(id: number) { if (!window.confirm('آیا از حذف این نشانی مطمئن هستید؟')) return; setError(''); setMessage(''); try { await api(`/account/addresses/${id}/`, { method: 'DELETE', guest: false }); await load(false); setMessage('نشانی با موفقیت حذف شد.') } catch { setError('حذف نشانی انجام نشد.') } }
  function edit(address: Address) {
    setEditingId(address.id)
    setForm({ title: address.title ?? '', recipient_first_name: address.recipient_first_name, recipient_last_name: address.recipient_last_name, recipient_phone: address.recipient_phone, province_id: String(address.province.id), city_id: String(address.city.id), district: address.district, street: address.street, alley: address.alley, plaque: address.plaque, unit: address.unit, postal_code: address.postal_code, additional_info: address.additional_info })
  }
  const set = (key: keyof FormData, value: string) => { setForm((current) => ({ ...current, [key]: value, ...(key === 'province_id' ? { city_id: '' } : {}) })); if (key === 'province_id') setCities([]) }
  if (!isLoading && !isAuthenticated) return <section className="mx-auto max-w-4xl px-page-margin-mobile py-section"><h1 className="font-headline text-headline-lg">نشانی‌ها</h1><p className="mt-gutter-md">برای مدیریت نشانی‌ها وارد حساب شوید.</p><Link className="text-dusty-pink-deep underline" to="/login">ورود</Link></section>
  return <section className="mx-auto max-w-5xl px-page-margin-mobile py-section lg:px-page-margin"><h1 className="font-headline text-headline-lg">نشانی‌های من</h1><p className="mt-gutter-xs font-body text-body-sm text-on-surface-muted">نشانی‌ها با استان و شهر فعال ثبت می‌شوند.</p>{error ? <p role="alert" className="mt-gutter-md bg-error-container p-gutter-sm text-error">{error}</p> : null}{message ? <p role="status" className="mt-gutter-md bg-surface-container p-gutter-sm text-on-surface">{message}</p> : null}<div className="mt-gutter-lg grid gap-gutter-lg lg:grid-cols-2"><div className="flex flex-col gap-gutter-sm">{loading ? <p>در حال دریافت نشانی‌ها…</p> : addresses.length === 0 ? <p>هنوز نشانی‌ای ثبت نشده است.</p> : addresses.map((address) => <article key={address.id} className="border border-outline-variant bg-surface-white p-gutter-md"><div className="flex justify-between"><strong>{address.title || `${address.recipient_first_name} ${address.recipient_last_name}`}</strong>{address.is_default ? <span>پیش‌فرض</span> : null}</div><p className="mt-gutter-xs text-body-sm">{address.recipient_first_name} {address.recipient_last_name} • {address.recipient_phone}</p><p className="mt-gutter-xs text-body-sm">{[address.province.name, address.city.name, address.district, address.street, address.alley ? `کوچه ${address.alley}` : '', `پلاک ${address.plaque}`, address.unit ? `واحد ${address.unit}` : ''].filter(Boolean).join('، ')}</p><div className="mt-gutter-sm flex gap-gutter-sm"><button type="button" className="text-label-sm underline" onClick={() => edit(address)}>ویرایش</button><button type="button" className="text-label-sm underline" onClick={() => void setDefault(address.id)}>پیش‌فرض</button><button type="button" className="text-label-sm text-error underline" onClick={() => void remove(address.id)}>حذف</button></div></article>)}</div><form onSubmit={(event) => void save(event)} className="flex flex-col gap-gutter-sm border border-outline-variant bg-surface-white p-gutter-md"><h2 className="font-title text-title-lg">{editingId ? 'ویرایش نشانی' : 'افزودن نشانی'}</h2>{([['title','عنوان'],['recipient_first_name','نام گیرنده'],['recipient_last_name','نام خانوادگی'],['recipient_phone','شماره تماس'],['district','منطقه/محله'],['street','خیابان'],['alley','کوچه'],['plaque','پلاک'],['unit','واحد'],['postal_code','کد پستی ده‌رقمی'],['additional_info','توضیحات تکمیلی']] as const).map(([key,label]) => <label key={key} className="flex flex-col gap-1 font-label text-label-sm">{label}<input required={['recipient_first_name','recipient_last_name','street','plaque','postal_code'].includes(key)} value={form[key]} onChange={(event) => set(key,event.target.value)} className="h-10 rounded-sm border border-outline-variant px-gutter-sm" /></label>)}<label className="flex flex-col gap-1 font-label text-label-sm">استان<select required value={form.province_id} onChange={(event) => set('province_id',event.target.value)} className="h-10 rounded-sm border border-outline-variant px-gutter-sm"><option value="">انتخاب استان</option>{provinces.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><label className="flex flex-col gap-1 font-label text-label-sm">شهر<select required value={form.city_id} onChange={(event) => set('city_id',event.target.value)} disabled={!form.province_id} className="h-10 rounded-sm border border-outline-variant px-gutter-sm"><option value="">انتخاب شهر</option>{cities.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><div className="flex gap-gutter-sm"><Button type="submit">ذخیره نشانی</Button>{editingId ? <Button type="button" variant="secondary" onClick={() => { setEditingId(null); setForm(blank) }}>انصراف</Button> : null}</div></form></div></section>
}
