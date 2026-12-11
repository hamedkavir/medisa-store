/* eslint-disable react-refresh/only-export-components */
import { lazy, Suspense } from 'react'
import type { ReactNode } from 'react'
import { createBrowserRouter, Navigate } from 'react-router'
import { RootLayout } from './layouts/RootLayout'

const HomePage = lazy(() => import('@/features/home/HomePage').then((module) => ({ default: module.HomePage })))
const CatalogPage = lazy(() => import('@/features/catalog/CatalogPage').then((module) => ({ default: module.CatalogPage })))
const SearchPage = lazy(() => import('@/features/search/SearchPage').then((module) => ({ default: module.SearchPage })))
const ProductPage = lazy(() => import('@/features/product/ProductPage').then((module) => ({ default: module.ProductPage })))
const CartPage = lazy(() => import('@/features/cart/CartPage').then((module) => ({ default: module.CartPage })))
const CheckoutPage = lazy(() => import('@/features/checkout/CheckoutPage').then((module) => ({ default: module.CheckoutPage })))
const LoginPage = lazy(() => import('@/features/auth/LoginPage').then((module) => ({ default: module.LoginPage })))
const AccountPage = lazy(() => import('@/features/account/AccountPage').then((module) => ({ default: module.AccountPage })))
const AddressesPage = lazy(() => import('@/features/account/AddressesPage').then((module) => ({ default: module.AddressesPage })))
const OrdersPage = lazy(() => import('@/features/account/OrdersPage').then((module) => ({ default: module.OrdersPage })))
const OrderDetailPage = lazy(() => import('@/features/account/OrdersPage').then((module) => ({ default: module.OrderDetailPage })))
const WishlistPage = lazy(() => import('@/features/wishlist/WishlistPage').then((module) => ({ default: module.WishlistPage })))
const NotFoundPage = lazy(() => import('@/pages/NotFoundPage').then((module) => ({ default: module.NotFoundPage })))

const AdminLoginPage = lazy(() =>
  import('@/features/admin/AdminLoginPage').then((module) => ({
    default: module.AdminLoginPage,
  })),
)

const AdminRoute = lazy(() =>
  import('@/features/admin/AdminRoute').then((module) => ({
    default: module.AdminRoute,
  })),
)

const AdminLayout = lazy(() =>
  import('@/features/admin/AdminLayout').then((module) => ({
    default: module.AdminLayout,
  })),
)

const AdminDashboardPage = lazy(() =>
  import('@/features/admin/AdminDashboardPage').then((module) => ({
    default: module.AdminDashboardPage,
  })),
)

const AdminProductsPage = lazy(() =>
  import('@/features/admin/AdminProductsPage').then((module) => ({
    default: module.AdminProductsPage,
  })),
)

function PageLoading() {
  return (
    <div role="status" className="container-editorial page-shell text-center font-body text-body-md text-on-surface-muted">
      در حال بارگذاری…
    </div>
  )
}

function LazyPage({ children }: { children: ReactNode }) {
  return <Suspense fallback={<PageLoading />}>{children}</Suspense>
}

export const router = createBrowserRouter([
  {
    path: '/admin/login',
    element: (
      <LazyPage>
        <AdminLoginPage />
      </LazyPage>
    ),
  },
  {
    path: '/admin',
    element: (
      <LazyPage>
        <AdminRoute />
      </LazyPage>
    ),
    children: [
      {
        element: (
          <LazyPage>
            <AdminLayout />
          </LazyPage>
        ),
        children: [
          {
            index: true,
            element: (
              <LazyPage>
                <AdminDashboardPage />
              </LazyPage>
            ),
          },
          {
            path: 'products',
            element: (
              <LazyPage>
                <AdminProductsPage />
              </LazyPage>
            ),
          },
          {
            path: '*',
            element: <Navigate to="/admin" replace />,
          },
        ],
      },
    ],
  },
  {
    path: '/',
    element: <RootLayout />,
    children: [
      { index: true, element: <LazyPage><HomePage /></LazyPage> },
      { path: 'catalog', element: <LazyPage><CatalogPage /></LazyPage> },
      { path: 'search', element: <LazyPage><SearchPage /></LazyPage> },
      { path: 'product/:slug', element: <LazyPage><ProductPage /></LazyPage> },
      { path: 'cart', element: <LazyPage><CartPage /></LazyPage> },
      { path: 'checkout', element: <LazyPage><CheckoutPage /></LazyPage> },
      { path: 'login', element: <LazyPage><LoginPage /></LazyPage> },
      { path: 'account', element: <LazyPage><AccountPage /></LazyPage> },
      { path: 'account/addresses', element: <LazyPage><AddressesPage /></LazyPage> },
      { path: 'account/orders', element: <LazyPage><OrdersPage /></LazyPage> },
      { path: 'account/orders/:id', element: <LazyPage><OrderDetailPage /></LazyPage> },
      { path: 'wishlist', element: <LazyPage><WishlistPage /></LazyPage> },
      { path: '*', element: <LazyPage><NotFoundPage /></LazyPage> },
    ],
  },
])
