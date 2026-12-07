/* eslint-disable react-refresh/only-export-components */
import { lazy, Suspense } from 'react'
import { createBrowserRouter } from 'react-router'
import { AccountPage } from '@/features/account/AccountPage'
import { LoginPage } from '@/features/auth/LoginPage'
import { CartPage } from '@/features/cart/CartPage'
import { CatalogPage } from '@/features/catalog/CatalogPage'
import { CheckoutPage } from '@/features/checkout/CheckoutPage'
import { HomePage } from '@/features/home/HomePage'
import { ProductPage } from '@/features/product/ProductPage'
import { SearchPage } from '@/features/search/SearchPage'
import { WishlistPage } from '@/features/wishlist/WishlistPage'
import { NotFoundPage } from '@/pages/NotFoundPage'
import { RootLayout } from './layouts/RootLayout'

const AddressesPage = lazy(() => import('@/features/account/AddressesPage').then((module) => ({ default: module.AddressesPage })))
const OrdersPage = lazy(() => import('@/features/account/OrdersPage').then((module) => ({ default: module.OrdersPage })))
const OrderDetailPage = lazy(() => import('@/features/account/OrdersPage').then((module) => ({ default: module.OrderDetailPage })))
const LoadingPage = <div role="status" className="px-page-margin-mobile py-section text-center font-body text-body-md">در حال بارگذاری…</div>

export const router = createBrowserRouter([
  {
    path: '/',
    element: <RootLayout />,
    children: [
      { index: true, element: <HomePage /> },
      { path: 'catalog', element: <CatalogPage /> },
      { path: 'search', element: <SearchPage /> },
      { path: 'product/:slug', element: <ProductPage /> },
      { path: 'cart', element: <CartPage /> },
      { path: 'checkout', element: <CheckoutPage /> },
      { path: 'login', element: <LoginPage /> },
      { path: 'account', element: <AccountPage /> },
      { path: 'account/addresses', element: <Suspense fallback={LoadingPage}><AddressesPage /></Suspense> },
      { path: 'account/orders', element: <Suspense fallback={LoadingPage}><OrdersPage /></Suspense> },
      { path: 'account/orders/:id', element: <Suspense fallback={LoadingPage}><OrderDetailPage /></Suspense> },
      { path: 'wishlist', element: <WishlistPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
])
