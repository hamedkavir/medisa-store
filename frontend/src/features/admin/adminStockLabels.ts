import type { StockCondition, StockMovementType } from './adminInventoryApi'

export const stockConditionLabels: Record<StockCondition, string> = {
  sellable: 'قابل فروش',
  quarantine: 'قرنطینه',
  damaged: 'آسیب‌دیده',
}

export const movementTypeLabels: Record<StockMovementType, string> = {
  opening: 'موجودی اولیه',
  receipt: 'ورود کالا',
  sale: 'خروج بابت فروش',
  return: 'برگشت کالا',
  transfer_out: 'خروج انتقالی',
  transfer_in: 'ورود انتقالی',
  status_change: 'تغییر وضعیت',
  adjustment: 'اصلاح موجودی',
  disposal: 'اسقاط کالا',
}
