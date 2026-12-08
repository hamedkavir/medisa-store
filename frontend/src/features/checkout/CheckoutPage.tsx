import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { api, apiList, ApiError } from '@/shared/lib/api'
import { getCart } from '@/shared/lib/storefront-api'
import { notifyCartUpdated } from '@/features/cart/cart-count-context'
import { useAuth } from '@/features/auth/useAuth'
import { CheckoutErrorState } from './components/CheckoutErrorState'
import { CheckoutSkeleton } from './components/CheckoutSkeleton'
import { CheckoutUnavailableState } from './components/CheckoutUnavailableState'
import { CheckoutView } from './components/CheckoutView'
import type { CheckoutAddress, CheckoutData, PaymentMethod } from './types'
import type { CartItem } from '@/features/cart/types'

type ApiAddress = { id: number; title: string | null; recipient_first_name: string; recipient_last_name: string; recipient_phone: string; city: { id: number; name: string }; province: { id: number; name: string }; district: string; street: string; plaque: string; unit: string; postal_code: string; additional_info: string; is_default: boolean }
type State = { status: 'loading' } | { status: 'error' } | { status: 'unavailable' } | { status: 'success'; data: CheckoutData }

const paymentMethods: PaymentMethod[] = [
  { id: 'online', title: 'پرداخت آنلاین', description: 'درگاه آنلاین هنوز از سوی فروشگاه پیکربندی نشده؛ ممکن است سفارش ثبت و رزرو شود و پرداخت بعداً در دسترس قرار گیرد.' },
  { id: 'card_to_card', title: 'کارت‌به‌کارت', description: 'پس از ثبت سفارش، اطلاعات پرداخت و ارسال رسید نمایش داده می‌شود.' },
  { id: 'cod', title: 'پرداخت هنگام تحویل', description: 'پرداخت در زمان دریافت سفارش.' },
]

function addressView(value: ApiAddress): CheckoutAddress {
  return { id: String(value.id), label: value.title ?? undefined, recipientName: `${value.recipient_first_name} ${value.recipient_last_name}`.trim(), phone: value.recipient_phone, province: value.province.name, city: value.city.name, district: value.district, street: `${value.street}، پلاک ${value.plaque}${value.unit ? `، واحد ${value.unit}` : ''}`, postalCode: value.postal_code, notes: value.additional_info }
}

function cartItems(payload: Awaited<ReturnType<typeof getCart>>): CartItem[] {
  return payload.items.map((item) => ({ id: item.id, variantId: item.variant_id, quantity: item.quantity, maxQuantity: item.available_quantity, unitPriceToman: item.unit_price_toman, lineTotalToman: item.line_total_toman, product: { id: item.product_id, slug: item.product_slug, title: item.product_name, price: item.unit_price_toman, image: item.image, isAvailable: item.available_quantity > 0 } }))
}

export function CheckoutPage() {
  const [state, setState] = useState<State>({ status: 'loading' })
  const [selectedAddress, setSelectedAddress] = useState<string>()
  const [paymentMethod, setPaymentMethod] = useState('cod')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [submitError, setSubmitError] = useState<string>()
  const [pendingAttempt, setPendingAttempt] = useState(() => Boolean(sessionStorage.getItem('medisa.checkout.pending')))
  const idempotencyKey = useRef<string | null>(null)
  const { isAuthenticated, isLoading } = useAuth()
  const navigate = useNavigate()

  useEffect(() => {
    if (isLoading) return
    if (!isAuthenticated) return
    let active = true
    Promise.all([getCart(), apiList<ApiAddress>('/account/addresses/')]).then(([cart, addresses]) => {
      if (!active) return
      const savedAddresses = addresses.map(addressView)
      setSelectedAddress(savedAddresses.find((address) => addresses.find((item) => String(item.id) === address.id)?.is_default)?.id ?? savedAddresses[0]?.id)
      if (cart.items.length === 0) setState({ status: 'unavailable' })
      else setState({ status: 'success', data: { items: cartItems(cart), savedAddresses, selectedAddressId: savedAddresses[0]?.id, paymentMethods, selectedPaymentMethodId: 'cod' } })
    }).catch(() => { if (active) setState({ status: 'error' }) })
    return () => { active = false }
  }, [isAuthenticated, isLoading])

  async function placeOrder() {
    if (!selectedAddress || !paymentMethod || isSubmitting) return
    setIsSubmitting(true)
    setSubmitError(undefined)
    const persisted = sessionStorage.getItem('medisa.checkout.pending')
    let requestAddress = Number(selectedAddress)
    let requestMethod = paymentMethod
    if (persisted) {
      try {
        const pending = JSON.parse(persisted) as { key: string; addressId: number; paymentMethod: string }
        idempotencyKey.current = pending.key
        requestAddress = pending.addressId
        requestMethod = pending.paymentMethod
      } catch { sessionStorage.removeItem('medisa.checkout.pending') }
    }
    idempotencyKey.current ??= crypto.randomUUID()
    sessionStorage.setItem('medisa.checkout.pending', JSON.stringify({ key: idempotencyKey.current, addressId: requestAddress, paymentMethod: requestMethod }))
    setPendingAttempt(true)
    try {
      const result = await api<{ order: { id: string }; payment?: { redirect_url?: string | null } | null }>('/checkout/', { method: 'POST', guest: false, headers: { 'Idempotency-Key': idempotencyKey.current }, body: { address_id: requestAddress, payment_method: requestMethod } })
      sessionStorage.removeItem('medisa.checkout.pending')
      setPendingAttempt(false)
      idempotencyKey.current = null
      try {
        const updatedCart = await getCart()
        notifyCartUpdated(updatedCart)
      } catch {
        // Order creation succeeded; cart refresh must not block navigation.
      }
      if (result.payment?.redirect_url) { window.location.assign(result.payment.redirect_url); return }
      navigate(`/account/orders/${result.order.id}`)
    } catch (error) {
      const payload = error instanceof ApiError && typeof error.data === 'object' && error.data !== null ? error.data as { order?: { id?: string } } : undefined
      if (error instanceof ApiError && error.status === 503 && payload?.order?.id) {
        sessionStorage.removeItem('medisa.checkout.pending')
        setPendingAttempt(false)
        idempotencyKey.current = null
        navigate(`/account/orders/${payload.order.id}?paymentUnavailable=1`)
      } else {
        if (!(error instanceof ApiError) || (error.status !== 0 && error.status < 500)) {
          sessionStorage.removeItem('medisa.checkout.pending')
          idempotencyKey.current = null
          setPendingAttempt(false)
        }
        setSubmitError(error instanceof ApiError && error.status === 0 ? 'وضعیت درخواست نامشخص است. با همان کلید امن دوباره تلاش کنید؛ سفارش تکراری ساخته نمی‌شود.' : error instanceof ApiError ? error.message : 'ثبت سفارش انجام نشد.')
      }
    } finally { setIsSubmitting(false) }
  }

  const data = state.status === 'success' ? { ...state.data, selectedAddressId: selectedAddress, selectedPaymentMethodId: paymentMethod } : null
  return (
    <section className="mx-auto w-full max-w-7xl px-page-margin-mobile py-section lg:px-page-margin">
      <nav aria-label="مسیر صفحه" className="flex flex-wrap items-center gap-gutter-xs font-label text-label-md text-on-surface-muted"><Link to="/">خانه</Link><span>/</span><Link to="/cart">سبد خرید</Link><span>/</span><span className="text-on-surface">تکمیل خرید</span></nav>
      <header className="mt-gutter-md flex flex-col gap-gutter-sm"><h1 className="font-headline text-headline-lg-mobile text-on-surface lg:text-headline-lg">تکمیل خرید</h1><p className="font-body text-body-md text-on-surface-muted">قیمت، موجودی و رزرو نهایی فقط در سرور بررسی می‌شود.</p></header>
      {isLoading || (isAuthenticated && state.status === 'loading') ? <CheckoutSkeleton /> : null}
      {!isLoading && !isAuthenticated ? <CheckoutUnavailableState /> : null}
      {isAuthenticated && state.status === 'error' ? <CheckoutErrorState /> : null}
      {isAuthenticated && state.status === 'unavailable' ? <CheckoutUnavailableState /> : null}
      {data ? <>{pendingAttempt ? <p role="status" className="mb-gutter-md border border-outline-variant bg-surface-container p-gutter-md">نتیجه درخواست قبلی نامشخص است. تلاش دوباره با همان نشانی، روش پرداخت و کلید امن انجام می‌شود.</p> : null}<CheckoutView data={data} isPlacingOrder={isSubmitting} onAddressSelect={(address) => setSelectedAddress(address.id)} onPaymentMethodChange={(method) => setPaymentMethod(method.id)} onPlaceOrder={selectedAddress ? () => void placeOrder() : undefined} />{submitError ? <p role="alert" className="mt-gutter-md rounded-sm bg-error-container p-gutter-md text-error">{submitError}</p> : null}{data.savedAddresses?.length === 0 ? <p className="mt-gutter-md">برای ادامه ابتدا <Link className="text-dusty-pink-deep underline" to="/account/addresses">آدرس تحویل</Link> ثبت کنید.</p> : null}{isSubmitting ? <p role="status" className="mt-gutter-sm">در حال ثبت سفارش…</p> : null}</> : null}
    </section>
  )
}
