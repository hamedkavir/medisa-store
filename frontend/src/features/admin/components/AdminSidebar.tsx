
import {
  ArrowLeftRight,
  Boxes,
  CreditCard,
  LayoutDashboard,
  Package,
  ShoppingBag,
  Tags,
  Users,
  Warehouse,
} from 'lucide-react'
import { AdminNavItem } from './AdminNavItem'

type AdminSidebarProps = {
  onNavigate?: () => void
}

function ComingSoonItem({
  icon: Icon,
  label,
}: {
  icon: typeof Package
  label: string
}) {
  return (
    <div className="admin-nav-item admin-nav-item-disabled" aria-disabled="true">
      <Icon size={18} strokeWidth={1.8} />
      <span>{label}</span>
      <span className="admin-coming-soon">به‌زودی</span>
    </div>
  )
}

export function AdminSidebar({ onNavigate }: AdminSidebarProps) {
  return (
    <aside className="admin-sidebar">
      <div className="admin-sidebar-brand">
        <span className="admin-brand-wordmark">MEDISA</span>
        <span className="admin-brand-caption">مدیریت فروشگاه</span>
      </div>

      <nav aria-label="ناوبری مدیریت" className="admin-sidebar-nav">
        <p className="admin-nav-group-title">نمای کلی</p>

        <AdminNavItem
          to="/admin"
          label="داشبورد"
          icon={LayoutDashboard}
          end
          onNavigate={onNavigate}
        />

        <p className="admin-nav-group-title">کاتالوگ</p>

        <AdminNavItem
          to="/admin/products"
          label="محصولات"
          icon={Package}
          onNavigate={onNavigate}
        />
        <ComingSoonItem icon={Tags} label="دسته‌بندی‌ها" />
        <ComingSoonItem icon={Boxes} label="برندها و مجموعه‌ها" />

        <p className="admin-nav-group-title">انبار و موجودی</p>

        <ComingSoonItem icon={Warehouse} label="انبارها و موجودی" />
        <ComingSoonItem icon={ArrowLeftRight} label="گردش کالا" />

        <p className="admin-nav-group-title">فروش</p>

        <ComingSoonItem icon={ShoppingBag} label="سفارش‌ها" />
        <ComingSoonItem icon={CreditCard} label="پرداخت‌ها" />

        <p className="admin-nav-group-title">مشتریان</p>

        <ComingSoonItem icon={Users} label="مدیریت مشتریان" />
      </nav>

      <div className="admin-sidebar-footer">
        <span>MEDISA Admin</span>
        <span>نسخه اول</span>
      </div>
    </aside>
  )
}
