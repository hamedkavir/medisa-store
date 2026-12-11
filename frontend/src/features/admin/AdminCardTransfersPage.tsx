import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Eye } from 'lucide-react'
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
  adminThClass,
  fetchAdminReceiptUrl,
  formatDateTime,
  hasPermission,
  labelFor,
} from './adminShared'
import { reviewCardTransfer } from './adminSalesApi'
import type { AdminCardTransferRow } from './adminSalesApi'
import { useAdminList } from './useAdminData'

const reviewLabels: Record<string, string> = {
  pending: 'در انتظار بررسی',
  approved: 'تأییدشده',
  rejected: 'ردشده',
}

const reviewTone: Record<string, 'neutral' | 'rose' | 'sage' | 'outline'> = {
  pending: 'rose',
  approved: 'sage',
  rejected: 'neutral',
}

function ReceiptViewer({ submissionId }: { submissionId: string }) {
  const [url, setUrl] = useState<string | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    let objectUrl: string | null = null
    fetchAdminReceiptUrl(`/staff/card-transfer-submissions/${submissionId}/receipt/`)
      .then((created) => {
        if (active) {
          objectUrl = created
          setUrl(created)
        } else {
          URL.revokeObjectURL(created)
        }
      })
      .catch((cause: unknown) => {
        if (active) setError(adminErrorMessage(cause))
      })
    return () => {
      active = false
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [submissionId])

  if (error) return <p role="alert" className="text-body-sm text-error">{error}</p>
  if (!url) return <p role="status" className="text-body-sm text-on-surface-muted">در حال دریافت رسید…</p>
  return <img src={url} alt="رسید واریز کارت‌به‌کارت" className="max-h-[70vh] w-full object-contain" />
}

function ReviewForm({ submissionId, approved, onDone }: { submissionId: string; approved: boolean; onDone: () => void }) {
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await reviewCardTransfer(submissionId, { approved, reason: reason.trim() })
      onDone()
    } catch (cause) {
      setError(adminErrorMessage(cause))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="flex flex-col gap-gutter-sm" onSubmit={(event) => void submit(event)}>
      {error && <p role="alert" className="text-body-sm text-error">{error}</p>}
      <Input label={approved ? 'دلیل تأیید' : 'دلیل رد'} required maxLength={255} value={reason} onChange={(event) => setReason(event.target.value)} />
      <div>
        <Button type="submit" size="sm" variant={approved ? 'primary' : 'secondary'} isLoading={busy}>
          {approved ? 'تأیید رسید' : 'رد رسید'}
        </Button>
      </div>
    </form>
  )
}

export function AdminCardTransfersPage() {
  const { user } = useAuth()
  const [reviewStatus, setReviewStatus] = useState('')
  const [orderNumber, setOrderNumber] = useState('')
  const [page, setPage] = useState(1)
  const queue = useAdminList<AdminCardTransferRow>(
    '/admin/card-transfer-submissions/',
    { review_status: reviewStatus || undefined, order_number: orderNumber.trim() || undefined },
    page,
  )
  const [selected, setSelected] = useState<AdminCardTransferRow | null>(null)
  const [decision, setDecision] = useState<'approve' | 'reject' | null>(null)
  const canReview = hasPermission(user, 'payments.review_cardtransfersubmission')

  function closeDetail() {
    setSelected(null)
    setDecision(null)
  }

  return (
    <section dir="rtl" className="flex flex-col gap-gutter-lg">
      <AdminPageHeader
        eyebrow="فروش"
        title="بررسی کارت‌به‌کارت"
        description="صف رسیدهای واریز کارت‌به‌کارت برای بررسی و تأیید یا رد"
      />

      {queue.error && <p role="alert" className="border border-error/40 bg-error/5 p-4 text-body-sm text-error">{queue.error}</p>}

      <div className="admin-card grid gap-3 sm:grid-cols-2">
        <select
          className={adminFieldClass}
          value={reviewStatus}
          onChange={(event) => {
            setReviewStatus(event.target.value)
            setPage(1)
          }}
          aria-label="فیلتر وضعیت بررسی"
        >
          <option value="">همه</option>
          {Object.entries(reviewLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select>
        <input
          className={adminFieldClass}
          dir="ltr"
          inputMode="numeric"
          value={orderNumber}
          onChange={(event) => {
            setOrderNumber(event.target.value)
            setPage(1)
          }}
          placeholder="شماره سفارش"
          aria-label="جستجوی شماره سفارش"
        />
      </div>

      <div className={adminTableCardClass}>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-right text-body-sm">
            <thead className="bg-surface-container text-on-surface-muted">
              <tr>
                <th className={adminThClass}>سفارش</th>
                <th className={adminThClass}>وضعیت بررسی</th>
                <th className={adminThClass}>ثبت رسید</th>
                <th className={adminThClass}>بررسی</th>
                <th className={adminThClass}>عملیات</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant">
              {queue.loading ? (
                <tr><td colSpan={5} className="px-5 py-10 text-center text-on-surface-muted">در حال دریافت صف…</td></tr>
              ) : queue.error ? (
                <tr><td colSpan={5} className="px-5 py-10 text-center text-error">دریافت صف ممکن نشد.</td></tr>
              ) : queue.rows.length === 0 ? (
                <tr><td colSpan={5} className="px-5 py-10 text-center text-on-surface-muted">رسیدی در صف نیست.</td></tr>
              ) : queue.rows.map((row) => (
                <tr key={row.id} className="transition-colors hover:bg-surface-container/60">
                  <td className={`${adminTdClass} tabular-nums`}>{formatNumberFa(row.order_number)}</td>
                  <td className={adminTdClass}><Badge variant={reviewTone[row.review_status]}>{labelFor(reviewLabels, row.review_status)}</Badge></td>
                  <td className={`${adminTdClass} whitespace-nowrap`}>{formatDateTime(row.created_at)}</td>
                  <td className={`${adminTdClass} whitespace-nowrap`}>{formatDateTime(row.reviewed_at)}</td>
                  <td className={adminTdClass}>
                    <Button size="sm" variant="ghost" leadingIcon={<Eye size={14} />} onClick={() => setSelected(row)}>بررسی</Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <AdminPagination page={page} hasNext={queue.hasNext} count={queue.count} disabled={queue.loading} onPageChange={setPage} />
      </div>

      <Modal open={selected !== null} onClose={closeDetail} title="بررسی رسید کارت‌به‌کارت" size="lg">
        {selected && (
          <div className="flex flex-col gap-gutter-lg">
            <p className="text-body-sm">
              سفارش شماره <span className="font-medium tabular-nums">{formatNumberFa(selected.order_number)}</span> ·{' '}
              {labelFor(reviewLabels, selected.review_status)}
            </p>
            {canReview
              ? <ReceiptViewer submissionId={selected.id} />
              : <p role="alert" className="text-body-sm text-error">مجوز مشاهده رسیدهای کارت‌به‌کارت را ندارید.</p>}
            {canReview && selected.review_status === 'pending' && (
              decision ? (
                <ReviewForm
                  submissionId={selected.id}
                  approved={decision === 'approve'}
                  onDone={() => {
                    closeDetail()
                    queue.reload()
                  }}
                />
              ) : (
                <div className="flex flex-wrap gap-gutter-sm border-t border-outline-variant pt-gutter-md">
                  <Button onClick={() => setDecision('approve')}>تأیید</Button>
                  <Button variant="secondary" onClick={() => setDecision('reject')}>رد</Button>
                </div>
              )
            )}
          </div>
        )}
      </Modal>
    </section>
  )
}
