import { useId, useState } from 'react'
import type { FormEvent } from 'react'
import { Button } from '@/shared/ui/Button'
import { Input } from '@/shared/ui/Input'
import type { CheckoutAddress } from '../types'

export interface CheckoutAddressFormProps {
  onSubmit?: (address: CheckoutAddress) => void
  disabled?: boolean
}

const emptyAddress: CheckoutAddress = {
  recipientName: '',
  phone: '',
  province: '',
  city: '',
  district: '',
  street: '',
  postalCode: '',
  notes: '',
}

export function CheckoutAddressForm({
  onSubmit,
  disabled = false,
}: CheckoutAddressFormProps) {
  const [address, setAddress] = useState<CheckoutAddress>(emptyAddress)
  const noteId = useId()

  function updateAddress(
    field: keyof CheckoutAddress,
    value: string,
  ) {
    setAddress((current) => ({ ...current, [field]: value }))
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!onSubmit || disabled) return

    onSubmit({
      recipientName: address.recipientName.trim(),
      phone: address.phone.trim(),
      province: address.province.trim(),
      city: address.city.trim(),
      district: address.district.trim(),
      street: address.street.trim(),
      postalCode: address.postalCode?.trim() || undefined,
      notes: address.notes?.trim() || undefined,
    })
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-gutter-md">
      <div className="grid gap-gutter-md sm:grid-cols-2">
        <Input
          label="نام و نام خانوادگی گیرنده"
          required
          disabled={disabled}
          value={address.recipientName}
          onChange={(event) => updateAddress('recipientName', event.target.value)}
          placeholder="نام کامل گیرنده"
        />
        <Input
          label="شماره تماس گیرنده"
          type="tel"
          inputMode="numeric"
          autoComplete="tel"
          required
          disabled={disabled}
          value={address.phone}
          onChange={(event) => updateAddress('phone', event.target.value)}
          placeholder="شماره تماس"
        />
        <Input
          label="استان"
          required
          disabled={disabled}
          value={address.province}
          onChange={(event) => updateAddress('province', event.target.value)}
          placeholder="استان"
        />
        <Input
          label="شهر"
          required
          disabled={disabled}
          value={address.city}
          onChange={(event) => updateAddress('city', event.target.value)}
          placeholder="شهر"
        />
        <Input
          label="منطقه"
          required
          disabled={disabled}
          value={address.district}
          onChange={(event) => updateAddress('district', event.target.value)}
          placeholder="منطقه"
        />
        <Input
          label="خیابان و پلاک"
          required
          disabled={disabled}
          value={address.street}
          onChange={(event) => updateAddress('street', event.target.value)}
          placeholder="خیابان، کوچه، پلاک"
        />
        <Input
          label="کد پستی"
          inputMode="numeric"
          autoComplete="postal-code"
          disabled={disabled}
          value={address.postalCode ?? ''}
          onChange={(event) => updateAddress('postalCode', event.target.value)}
          placeholder="کد پستی"
        />
        <Input
          label="توضیحات تکمیلی"
          disabled={disabled}
          value={address.notes ?? ''}
          onChange={(event) => updateAddress('notes', event.target.value)}
          placeholder="توضیحات برای تحویل"
        />
      </div>

      <Button
        type="submit"
        size="lg"
        fullWidth
        disabled={disabled || !onSubmit}
        aria-describedby={!onSubmit ? noteId : undefined}
      >
        ادامه و انتخاب روش ارسال
      </Button>

      {!onSubmit ? (
        <p id={noteId} className="font-body text-body-sm text-on-surface-muted">
          ثبت آدرس پس از اتصال حساب کاربری فعال می‌شود.
        </p>
      ) : null}
    </form>
  )
}
