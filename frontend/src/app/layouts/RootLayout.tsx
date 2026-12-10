import { Outlet } from 'react-router'
import { Footer } from './Footer'
import { Header } from './Header'
import { MobileBottomNav } from './MobileBottomNav'
import { CartCountProvider } from '@/features/cart/CartCountProvider'

export function RootLayout() {
  return (
    <CartCountProvider>
      <div className="flex min-h-svh flex-col bg-surface font-body text-on-surface">
        <a
          href="#main-content"
          className="sr-only focus:not-sr-only focus:absolute focus:right-gutter-md focus:top-gutter-md focus:z-70 focus:rounded-sm focus:bg-primary focus:px-gutter-md focus:py-gutter-sm focus:font-label focus:text-label-md focus:text-on-primary"
        >
          پرش به محتوای اصلی
        </a>

        <Header />

        <main
          id="main-content"
          className="flex-1 pb-[calc(5rem+env(safe-area-inset-bottom))] lg:pb-0"
        >
          <Outlet />
        </main>

        <Footer />
        <MobileBottomNav />
      </div>
    </CartCountProvider>
  )
}
