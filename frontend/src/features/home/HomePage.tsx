import { useEffect, useState } from 'react'
import { ArrowLeft, Leaf, Sparkles, Truck } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { Link } from 'react-router'
import { cn } from '@/shared/lib/cn'
import { Badge } from '@/shared/ui/Badge'
import { Icon } from '@/shared/ui/Icon'
import { EditorialArtwork } from './components/EditorialArtwork'
import { listProducts } from '@/shared/lib/storefront-api'
import type { CatalogProduct } from '@/features/catalog/types'
import { ProductCard, ProductCardSkeleton } from '@/features/catalog/components/ProductCard'
import { api } from '@/shared/lib/api'

interface BrandValue {
  icon: LucideIcon
  title: string
  description: string
}

const brandValues: BrandValue[] = [
  {
    icon: Sparkles,
    title: 'انتخاب ساده',
    description: 'مجموعه‌ای محدود و دقیق، بدون شلوغی.',
  },
  {
    icon: Leaf,
    title: 'کیفیت ماندگار',
    description: 'تمرکز بر پارچه، دوخت و جزئیات.',
  },
  {
    icon: Truck,
    title: 'ارسال سراسری',
    description: 'تحویل سفارش‌ها به سراسر ایران.',
  },
]

const primaryActionClasses =
  'inline-flex h-11 items-center justify-center gap-gutter-sm rounded-sm bg-primary px-gutter-xl font-label text-label-lg text-on-primary transition-colors duration-state-change hover:opacity-90'

const secondaryActionClasses =
  'inline-flex h-11 items-center justify-center gap-gutter-sm rounded-sm border border-primary bg-surface-white px-gutter-lg font-label text-label-lg text-on-surface transition-colors duration-state-change hover:bg-surface-container'

function SectionHeading({
  title,
  description,
  actionLabel,
  actionTo,
}: {
  title: string
  description: string
  actionLabel: string
  actionTo: string
}) {
  return (
    <div className="mb-gutter-lg flex flex-col gap-gutter-sm sm:flex-row sm:items-end sm:justify-between">
      <div className="flex flex-col gap-gutter-xs">
        <h2 className="font-headline text-headline-lg-mobile text-on-surface text-balance lg:text-headline-lg">
          {title}
        </h2>
        <p className="font-body text-body-md text-on-surface-muted text-pretty">
          {description}
        </p>
      </div>

      <Link
        to={actionTo}
        className="inline-flex w-fit items-center gap-gutter-xs font-label text-label-lg text-on-surface transition-colors duration-state-change hover:text-dusty-pink-deep"
      >
        {actionLabel}
        <Icon icon={ArrowLeft} size="sm" />
      </Link>
    </div>
  )
}

export function HomePage() {
  const [products, setProducts] = useState<CatalogProduct[]>([])
  const [productsStatus, setProductsStatus] = useState<'loading' | 'success' | 'error'>('loading')
  const [categories, setCategories] = useState<Array<{ id: string; slug: string; name: string }>>([])
  useEffect(() => { let active = true; listProducts(new URLSearchParams({ sort: 'newest' })).then((items) => { if (active) { setProducts(items.slice(0, 4)); setProductsStatus('success') } }).catch(() => { if (active) setProductsStatus('error') }); return () => { active = false } }, [])
  useEffect(() => { let active = true; api<Array<{ id: string; slug: string; name: string }>>('/catalog/categories/', { guest: false }).then((items) => { if (active) setCategories(items) }).catch(() => { if (active) setCategories([]) }); return () => { active = false } }, [])
  return (
    <>
      <section className="border-b border-outline-variant bg-surface-container">
        <div className="mx-auto max-w-7xl px-page-margin-mobile py-section lg:px-page-margin">
          <div className="grid items-center gap-gutter-xl lg:grid-cols-12">
            <div className="order-2 flex flex-col items-start gap-gutter-md lg:order-1 lg:col-span-5">
              <Badge variant="sage" size="md">
                کالکشن جدید
              </Badge>

              <h1 className="font-display text-display-lg-mobile text-on-surface text-balance lg:text-display-lg">
                استایل تو، امضای تو
              </h1>

              <p className="max-w-prose font-body text-body-lg text-on-surface-muted text-pretty">
                مجموعه‌ای از پوشاک زنانه با تمرکز بر انتخاب‌های ساده، کیفیت
                ماندگار و جزئیاتی که استایل روزمره و مناسبتی را کامل می‌کند.
              </p>

              <div className="flex flex-wrap items-center gap-gutter-sm">
                <Link to="/catalog" className={primaryActionClasses}>
                  مشاهده کاتالوگ
                  <Icon icon={ArrowLeft} size="sm" />
                </Link>
                <a href="#categories" className={secondaryActionClasses}>
                  دسته‌بندی‌ها
                </a>
              </div>
            </div>

            <div className="order-1 lg:order-2 lg:col-span-7">
              <EditorialArtwork label="ترکیب بصری برند مدیسا با رنگ‌های شیری، رز و مریم‌گلی" />
            </div>
          </div>
        </div>
      </section>

      <section
        id="categories"
        className="mx-auto max-w-7xl px-page-margin-mobile py-section lg:px-page-margin"
      >
        <SectionHeading
          title="دسته‌بندی‌ها"
          description="انتخابی دقیق برای استایل روزمره و مناسبتی."
          actionLabel="همه دسته‌بندی‌ها"
          actionTo="/catalog"
        />

        <div className="no-scrollbar flex gap-gutter-sm overflow-x-auto pb-gutter-xs md:grid md:grid-cols-3 md:overflow-visible lg:grid-cols-6">
          {[{ id: 'newest', label: 'جدیدترین‌ها', to: '/catalog?sort=newest' }, ...categories.map((category) => ({ id: category.id, label: category.name, to: `/catalog?group=${encodeURIComponent(category.slug)}` }))].map((category) => (
            <Link
              key={category.id}
              to={category.to}
              className="group flex min-w-40 shrink-0 flex-col justify-between gap-gutter-md rounded-sm border border-outline-variant bg-surface-white p-gutter-md transition-colors duration-state-change hover:border-primary md:min-w-0"
            >
              <span className="font-title text-title-md text-on-surface">
                {category.label}
              </span>
              <span className="flex items-center justify-between text-on-surface-muted">
                <span className="font-body text-body-sm">مشاهده</span>
                <Icon
                  icon={ArrowLeft}
                  size="sm"
                  className="transition-transform duration-state-change group-hover:-translate-x-0.5"
                />
              </span>
            </Link>
          ))}
        </div>
      </section>

      <section className="border-y border-outline-variant bg-surface-white">
        <div className="mx-auto max-w-7xl px-page-margin-mobile py-section lg:px-page-margin">
          <div className="grid items-center gap-gutter-xl lg:grid-cols-12">
            <div className="lg:col-span-7">
              <EditorialArtwork
                variant="seasonal"
                label="ترکیب بصری کالکشن فصلی مدیسا"
              />
            </div>

            <div className="flex flex-col items-start gap-gutter-md lg:col-span-5">
              <Badge variant="rose" size="md">
                کالکشن فصل
              </Badge>

              <h2 className="font-headline text-headline-lg-mobile text-on-surface text-balance lg:text-headline-lg">
                انتخاب‌های تازه برای استایل روزمره
              </h2>

              <p className="max-w-prose font-body text-body-md text-on-surface-muted text-pretty">
                کالکشن فصلی مدیسا با تمرکز بر رنگ‌های خنثی، خطوط ساده و
                پارچه‌هایی انتخاب می‌شود که در استایل روزمره و مناسبتی کنار هم
                بنشینند.
              </p>

              <Link to="/catalog?sort=newest" className={primaryActionClasses}>
                کشف کالکشن
                <Icon icon={ArrowLeft} size="sm" />
              </Link>
            </div>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-page-margin-mobile py-section lg:px-page-margin">
        <SectionHeading title="تازه‌های مدیسا" description="محصولات منتشرشده و قابل خرید از کاتالوگ فروشگاه." actionLabel="مشاهده همه" actionTo="/catalog?sort=newest" />
        {productsStatus === 'loading' ? <div role="status" className="grid grid-cols-2 gap-gutter-sm sm:grid-cols-4 sm:gap-gutter-md">{Array.from({ length: 4 }, (_, index) => <ProductCardSkeleton key={index} />)}</div> : null}
        {productsStatus === 'error' ? <p role="alert" className="font-body text-body-md text-error">دریافت محصولات تازه انجام نشد. <Link className="underline" to="/catalog">مرور کاتالوگ</Link></p> : null}
        {productsStatus === 'success' && products.length === 0 ? <p className="font-body text-body-md text-on-surface-muted">در حال حاضر محصولی برای نمایش وجود ندارد.</p> : null}
        {productsStatus === 'success' && products.length > 0 ? <div className="grid grid-cols-2 gap-gutter-sm sm:grid-cols-4 sm:gap-gutter-md">{products.map((product) => <ProductCard key={product.id} product={product} />)}</div> : null}
      </section>

      <section
        id="brand-story"
        className="mx-auto max-w-7xl px-page-margin-mobile py-section-lg lg:px-page-margin"
      >
        <div className="grid gap-gutter-xl lg:grid-cols-12 lg:items-start">
          <div className="flex flex-col gap-gutter-md lg:col-span-7">
            <span className="font-label text-label-md text-dusty-pink-deep">
              داستان مدیسا
            </span>

            <h2 className="font-headline text-headline-lg-mobile text-on-surface text-balance lg:text-headline-lg">
              امضای استایل، در جزئیات
            </h2>

            <p className="max-w-prose font-body text-body-lg text-on-surface-muted text-pretty">
              مدیسا با باور به این که زیبایی در سادگی، کیفیت بافت و انتخاب
              آگاهانه است، مجموعه‌ای از پوشاک زنانه را برای استایل روزمره و
              مناسبتی ارائه می‌کند. «استایل تو، امضای تو» دعوتی است برای
              انتخابی ماندگار و از آنِ خودت.
            </p>
          </div>

          <div className="grid gap-gutter-sm sm:grid-cols-3 lg:col-span-5 lg:grid-cols-1">
            {brandValues.map((value) => (
              <div
                key={value.title}
                className="border border-outline-variant bg-surface-container p-gutter-md"
              >
                <Icon
                  icon={value.icon}
                  size="lg"
                  className="text-on-surface"
                />
                <h3 className="mt-gutter-sm font-title text-title-md text-on-surface">
                  {value.title}
                </h3>
                <p className="mt-gutter-xs font-body text-body-sm text-on-surface-muted">
                  {value.description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="border-t border-outline-variant bg-dusty-pink-tint py-section">
        <div className="mx-auto max-w-3xl px-page-margin-mobile text-center lg:px-page-margin">
          <h2 className="font-headline text-headline-lg-mobile text-on-dusty-pink text-balance lg:text-headline-lg">
            استایل خودت را انتخاب کن
          </h2>

          <p className="mx-auto mt-gutter-sm max-w-prose font-body text-body-md text-dusty-pink-deep text-pretty">
            کاتالوگ مدیسا را ببین و انتخاب‌های تازه را برای استایل بعدی‌ات پیدا
            کن.
          </p>

          <Link to="/catalog" className={cn(primaryActionClasses, 'mt-gutter-md')}>
            شروع خرید
          </Link>
        </div>
      </section>
    </>
  )
}
