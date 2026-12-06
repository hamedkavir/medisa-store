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
      { path: 'wishlist', element: <WishlistPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
])
