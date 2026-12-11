
import {
  ArrowLeftRight,
  BadgeCheck,
  Boxes,
  CreditCard,
  Layers,
  LayoutDashboard,
  Package,
  Receipt,
  ShoppingBag,
  SlidersHorizontal,
  Tags,
  Users,
  Warehouse,
} from 'lucide-react'
import { AdminNavItem } from './AdminNavItem'

type AdminSidebarProps = {
  onNavigate?: () => void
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

        <AdminNavItem to="/admin/products" label="محصولات" icon={Package} onNavigate={onNavigate} />
        <AdminNavItem to="/admin/categories" label="دسته‌بندی‌ها" icon={Tags} onNavigate={onNavigate} />
        <AdminNavItem to="/admin/brands" label="برندها" icon={BadgeCheck} onNavigate={onNavigate} />
        <AdminNavItem to="/admin/collections" label="مجموعه‌ها" icon={Layers} onNavigate={onNavigate} />
        <AdminNavItem to="/admin/attributes" label="ویژگی‌ها" icon={SlidersHorizontal} onNavigate={onNavigate} />

        <p className="admin-nav-group-title">انبار و موجودی</p>

        <AdminNavItem to="/admin/inventory" label="انبارها و موجودی" icon={Warehouse} onNavigate={onNavigate} />
        <AdminNavItem to="/admin/transfers" label="گردش کالا" icon={ArrowLeftRight} onNavigate={onNavigate} />

        <p className="admin-nav-group-title">فروش</p>

        <AdminNavItem to="/admin/orders" label="سفارش‌ها" icon={ShoppingBag} onNavigate={onNavigate} />
        <AdminNavItem to="/admin/payments" label="پرداخت‌ها" icon={CreditCard} onNavigate={onNavigate} />
        <AdminNavItem to="/admin/card-transfers" label="کارت‌به‌کارت" icon={Receipt} onNavigate={onNavigate} />

        <p className="admin-nav-group-title">مشتریان</p>

        <AdminNavItem to="/admin/customers" label="مدیریت مشتریان" icon={Users} onNavigate={onNavigate} />
      </nav>

      <div className="admin-sidebar-footer">
        <span>MEDISA Admin</span>
        <span>نسخه اول</span>
      </div>
    </aside>
  )
}
