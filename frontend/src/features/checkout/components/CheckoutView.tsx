import { cn } from '@/shared/lib/cn'
import { Link } from 'react-router'
import type { CheckoutActions, CheckoutAddress, CheckoutData } from '../types'
import { CheckoutAddressForm } from './CheckoutAddressForm'
import { CheckoutOrderSummary } from './CheckoutOrderSummary'
import { CheckoutPaymentMethods } from './CheckoutPaymentMethods'
import { CheckoutShippingMethods } from './CheckoutShippingMethods'
import { CheckoutStepper } from './CheckoutStepper'

export interface CheckoutViewProps extends CheckoutActions {
  data: CheckoutData
  isPlacingOrder?: boolean
}

function formatAddress(address: CheckoutAddress): string {
  return [address.province, address.city, address.district, address.street]
    .filter(Boolean)
    .join('، ')
}

export function CheckoutView({
  data,
  onAddressSelect,
  onAddressSubmit,
  onShippingMethodChange,
  onPaymentMethodChange,
  onPlaceOrder,
  isPlacingOrder = false,
}: CheckoutViewProps) {
  const savedAddresses = data.savedAddresses ?? []
  const selectedShippingMethod = data.shippingMethods?.find(
    (method) => method.id === data.selectedShippingMethodId,
  )

  return (
    <div className="flex flex-col gap-gutter-lg">
      <CheckoutStepper currentStepId={data.currentStep ?? 'address'} />

      <div className="grid gap-gutter-xl lg:grid-cols-12 lg:items-start">
        <div className="flex flex-col gap-gutter-xl lg:col-span-8">
          <section className="flex flex-col gap-gutter-md rounded-sm border border-outline-variant bg-surface-white p-gutter-lg">
            <h2 className="font-title text-title-lg text-on-surface">
              آدرس تحویل
            </h2>

            {savedAddresses.length > 0 ? (
              <div className="grid gap-gutter-sm sm:grid-cols-2">
                {savedAddresses.map((address, index) => {
                  const selected = address.id === data.selectedAddressId

                  return (
                    <label
                      key={address.id ?? `${index}-${address.recipientName}`}
                      className={cn(
                        'flex items-start gap-gutter-sm rounded-sm border p-gutter-md transition-colors duration-state-change',
                        selected
                          ? 'border-primary bg-surface-container'
                          : 'border-outline-variant bg-surface-white hover:border-primary',
                      )}
                    >
                      <input
                        type="radio"
                        name="saved-address"
                        className="mt-1 accent-primary"
                        checked={selected}
                        disabled={!onAddressSelect}
                        onChange={() => onAddressSelect?.(address)}
                      />

                      <span className="flex flex-1 flex-col gap-gutter-xs">
                        <span className="font-title text-title-md text-on-surface">
                          {address.label ?? address.recipientName}
                        </span>
                        <span className="font-body text-body-sm text-on-surface-muted tabular-nums">
                          {address.recipientName} • {address.phone}
                        </span>
                        <span className="font-body text-body-sm text-on-surface-muted">
                          {formatAddress(address)}
                        </span>
                      </span>
                    </label>
                  )
                })}
              </div>
            ) : null}

            <div className="flex flex-col gap-gutter-sm border-t border-outline-variant pt-gutter-md">
              <h3 className="font-title text-title-md text-on-surface">
                {savedAddresses.length > 0
                  ? 'یا ثبت آدرس جدید'
                  : 'ثبت آدرس جدید'}
              </h3>
              {onAddressSubmit ? <CheckoutAddressForm onSubmit={onAddressSubmit} /> : <p className="font-body text-body-sm text-on-surface-muted">برای افزودن یا ویرایش نشانی از <Link className="text-dusty-pink-deep underline" to="/account/addresses">مدیریت نشانی‌ها</Link> استفاده کنید.</p>}
            </div>
          </section>

          {data.shippingMethods?.length ? (
            <section className="rounded-sm border border-outline-variant bg-surface-white p-gutter-lg">
              <CheckoutShippingMethods
                methods={data.shippingMethods}
                selectedId={data.selectedShippingMethodId}
                onChange={onShippingMethodChange}
                disabled={!onShippingMethodChange}
              />
            </section>
          ) : null}

          {data.paymentMethods?.length ? (
            <section className="rounded-sm border border-outline-variant bg-surface-white p-gutter-lg">
              <CheckoutPaymentMethods
                methods={data.paymentMethods}
                selectedId={data.selectedPaymentMethodId}
                onChange={onPaymentMethodChange}
                disabled={!onPaymentMethodChange}
              />
            </section>
          ) : null}
        </div>

        <aside className="lg:col-span-4">
          <div className="lg:sticky lg:top-24">
            <CheckoutOrderSummary
              items={data.items}
              shippingPrice={selectedShippingMethod?.price}
            isPlacingOrder={isPlacingOrder}
              onPlaceOrder={onPlaceOrder}
            />
          </div>
        </aside>
      </div>
    </div>
  )
}
