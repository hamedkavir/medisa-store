import { useEffect, useState } from 'react'
import { ArrowUpLeft } from 'lucide-react'
import { Link } from 'react-router'
import { api } from '@/shared/lib/api'
import { listProducts } from '@/shared/lib/storefront-api'
import type { CatalogProduct } from '@/features/catalog/types'
import { ProductCardSkeleton } from '@/features/catalog/components/ProductCard'
import { ProductRail } from '@/features/home/components/ProductRail'
import { ResilientImage } from '@/shared/ui/ResilientImage'
import { cn } from '@/shared/lib/cn'


type HomeProduct = CatalogProduct & {
  category?: { label: string; group?: string }
  gallery?: Array<{ id: string; src: string | null; alt: string }>
}

type HomeCategory = { id: string; slug: string; name: string }
type HomeCollection = { id: string; slug: string; name: string }

function isCuratedBestsellerCollection(collection: HomeCollection) {
  const identity = `${collection.slug} ${collection.name}`.toLocaleLowerCase()
  return /best.?sell|popular|bestseller/i.test(identity)
}

function SectionHeading({
  eyebrow,
  title,
  description,
  actionLabel,
  actionTo,
}: {
  eyebrow: string
  title: string
  description?: string
  actionLabel?: string
  actionTo?: string
}) {
  return (
    <div className="mb-gutter-lg flex flex-col gap-gutter-md sm:flex-row sm:items-end sm:justify-between">
      <div className="flex max-w-2xl flex-col gap-gutter-xs">
        <span className="eyebrow">{eyebrow}</span>
        <h2 className="editorial-title text-headline-lg-mobile text-on-surface lg:text-headline-lg">
          {title}
        </h2>
        {description ? (
          <p className="max-w-prose font-body text-body-md leading-7 text-on-surface-muted text-pretty">
            {description}
          </p>
        ) : null}
      </div>
      {actionLabel && actionTo ? (
        <Link
          to={actionTo}
          className="link-editorial w-fit shrink-0 text-on-surface"
        >
          {actionLabel}
          <ArrowUpLeft aria-hidden="true" size={15} />
        </Link>
      ) : null}
    </div>
  )
}

export function HomePage() {
  const [products, setProducts] = useState<HomeProduct[]>([])
  const [productsStatus, setProductsStatus] = useState<'loading' | 'success' | 'error'>('loading')
  const [categories, setCategories] = useState<HomeCategory[]>([])
  const [categoriesStatus, setCategoriesStatus] = useState<'loading' | 'success' | 'error'>('loading')
  const [categoryProducts, setCategoryProducts] = useState<Record<string, HomeProduct[]>>({})
  const [bestsellers, setBestsellers] = useState<CatalogProduct[]>([])
  const [bestsellersStatus, setBestsellersStatus] = useState<
    'hidden' | 'loading' | 'success' | 'error'
  >('loading')

  useEffect(() => {
    let active = true

    listProducts(new URLSearchParams({ sort: 'newest' }))
      .then((items) => {
        if (!active) return
        setProducts(items.filter((product) => product.image).slice(0, 12))
        setProductsStatus('success')
      })
      .catch(() => {
        if (active) setProductsStatus('error')
      })

    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    let active = true

    api<HomeCategory[]>('/catalog/categories/', { guest: false })
      .then((items) => {
        if (!active) return
        setCategories(items)
        setCategoriesStatus('success')
      })
      .catch(() => {
        if (!active) return
        setCategories([])
        setCategoriesStatus('error')
      })

    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    if (!categories.length) return

    let active = true
    Promise.all(
      categories.map(async (category) => {
        const items = await listProducts(
          new URLSearchParams({ category: category.slug, sort: 'newest' }),
        ).catch(() => [] as HomeProduct[])

        return [
          category.slug,
          items.filter((product) => product.image).slice(0, 4),
        ] as const
      }),
    ).then((entries) => {
      if (active) setCategoryProducts(Object.fromEntries(entries))
    })

    return () => {
      active = false
    }
  }, [categories])

  useEffect(() => {
  let active = true

  api<HomeCollection[]>('/catalog/collections/', { guest: false })
    .then(async (collections) => {
      const collection = collections.find(isCuratedBestsellerCollection)

      if (!collection) {
        if (active) setBestsellersStatus('hidden')
        return
      }

      const items = await listProducts(
        new URLSearchParams({
          collection: collection.slug,
          sort: 'newest',
        }),
      )

      if (!active) return

      setBestsellers(items.filter((product) => product.image).slice(0, 4))
      setBestsellersStatus('success')
    })
    .catch(() => {
      if (active) setBestsellersStatus('error')
    })

  return () => {
    active = false
  }
}, [])

  const newArrivals = products.slice(0, 5)
  const moreProducts = products.slice(5, 9)
  const seasonalImage = products[5]?.image ?? products[1]?.image ?? products[0]?.image ?? null
  const featuredCategories = categories
    .filter((category) => (categoryProducts[category.slug]?.length ?? 0) > 0)
    .slice(0, 2)

  const categoryItems = categories.map((category) => ({
    ...category,
    image:
      categoryProducts[category.slug]?.[0]?.image ??
      products.find((product) => product.category?.group === category.slug)?.image ??
      null,
  }))
  const bestsellersAvailable =
  bestsellersStatus === 'success' && bestsellers.length > 0

  return (
    <>
      <section className="overflow-hidden border-b border-outline-variant bg-[#F4EFE8]">
        <div className="container-editorial grid items-center gap-gutter-lg py-gutter-lg sm:py-section lg:grid-cols-2 lg:gap-section-lg lg:py-section-lg">
          <div className="order-2 flex flex-col items-start gap-gutter-md lg:order-1 lg:py-gutter-xl">
            <span className="eyebrow">MEDISA / NEW SEASON</span>
            <h1 className="editorial-title text-display-lg-mobile leading-tight text-on-surface sm:text-headline-lg lg:text-display-lg">
              استایل تو،
              <br />
              امضای تو
            </h1>
            <p className="max-w-lg font-body text-body-md leading-8 text-on-surface-muted text-pretty lg:text-body-lg">
              مجموعه‌ای از انتخاب‌های ظریف برای استایلی که امضای خودت را دارد؛
              جزئیات را ببین و ترکیب دلخواهت را پیدا کن.
            </p>
            <div className="flex flex-wrap items-center gap-gutter-md">
              <Link
                to="/catalog?sort=newest"
                className="inline-flex min-h-12 items-center gap-gutter-sm bg-primary px-gutter-lg font-label text-label-md text-on-primary transition-colors hover:bg-dusty-pink-deep"
              >
                مشاهده کالکشن جدید
                <ArrowUpLeft aria-hidden="true" size={16} />
              </Link>
              <Link to="/catalog" className="link-editorial text-on-surface">
                همه محصولات
              </Link>
            </div>
          </div>

          <div className="order-1 grid grid-cols-[0.82fr_1.18fr] gap-gutter-sm lg:order-2">
            <div className="grid gap-gutter-sm">
              {[products[1], products[2]].map((product, index) => (
                <Link
                  key={product?.id ?? index}
                  to={product ? `/product/${product.slug}` : '/catalog'}
                  className="group relative block aspect-[4/5] overflow-hidden bg-surface-container"
                >
                  <ResilientImage
                    src={product?.image ?? null}
                    alt={product?.title ?? 'محصولات مدیسا'}
                    fit="cover"
                    className="transition-transform duration-700 group-hover:scale-105"
                  />
                  <span className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/65 to-transparent p-gutter-sm pt-10 font-title text-title-sm text-white">
                    {product?.title ?? 'کالکشن مدیسا'}
                  </span>
                </Link>
              ))}
            </div>
            <Link
              to={products[0] ? `/product/${products[0].slug}` : '/catalog'}
              className="group relative block aspect-[3/4] overflow-hidden bg-surface-container sm:aspect-[4/5] lg:aspect-auto"
            >
              <ResilientImage
                src={products[0]?.image ?? null}
                alt={products[0]?.title ?? 'کالکشن جدید مدیسا'}
                fit="cover"
                className="transition-transform duration-700 group-hover:scale-105"
              />
              <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/70 via-black/15 to-transparent p-gutter-md pt-20 text-white sm:p-gutter-lg">
                <span className="font-brand text-label-sm tracking-widest text-white/80">MEDISA / NEW SEASON</span>
                <p className="mt-2 font-title text-title-lg sm:text-headline-md">
                  انتخابی برای امضای استایل تو
                </p>
              </div>
            </Link>
          </div>
        </div>
      </section>

      <section aria-label="مزایای خرید از مدیسا" className="border-b border-outline-variant bg-surface-white">
        <div className="container-editorial grid grid-cols-2 gap-gutter-sm py-gutter-md sm:grid-cols-4 sm:gap-gutter-md">
          {[
            { title: 'ارسال سریع سراسری', description: 'تحویل سفارش در سراسر ایران', icon: '↗' },
            { title: 'ضمانت تعویض ۷ روزه', description: 'خرید با خیال آسوده', icon: '✓' },
            { title: 'پرداخت امن', description: 'پرداخت مطمئن و آسان', icon: '◈' },
            { title: 'پشتیبانی مشتریان', description: 'همراهت در مسیر خرید', icon: '♡' },
          ].map((item) => (
            <div key={item.title} className="flex items-center gap-gutter-sm py-gutter-xs">
              <span aria-hidden="true" className="flex size-9 shrink-0 items-center justify-center rounded-full bg-dusty-pink-tint font-label text-label-md text-dusty-pink-deep">
                {item.icon}
              </span>
              <span className="flex min-w-0 flex-col gap-0.5">
                <span className="font-label text-label-sm text-on-surface">{item.title}</span>
                <span className="font-body text-[11px] text-on-surface-muted">{item.description}</span>
              </span>
            </div>
          ))}
        </div>
      </section>

      <section id="categories" className="container-editorial py-section lg:py-section-lg">
        <SectionHeading
          eyebrow="DISCOVER MEDISA"
          title="دسته‌بندی محصولات"
          description="انتخابی دقیق از میان دسته‌های موجود در کاتالوگ مدیسا."
          actionLabel="همه دسته‌بندی‌ها"
          actionTo="/catalog"
        />

        {categoriesStatus === 'loading' ? (
          <div role="status" aria-label="در حال بارگذاری دسته‌بندی‌ها" className="grid grid-cols-2 gap-gutter-sm sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-7">
            {Array.from({ length: 7 }, (_, index) => (
              <div key={index} className="aspect-[4/5] animate-pulse bg-surface-container" />
            ))}
          </div>
        ) : null}

        {categoriesStatus === 'error' ? (
          <p role="alert" className="font-body text-body-md text-error">
            دریافت دسته‌بندی‌ها انجام نشد. <Link className="underline" to="/catalog">مرور کاتالوگ</Link>
          </p>
        ) : null}

        {categoriesStatus === 'success' && categoryItems.length === 0 ? (
          <p className="font-body text-body-md text-on-surface-muted">
            در حال حاضر دسته‌بندی‌ای برای نمایش وجود ندارد.
          </p>
        ) : null}

        {categoriesStatus === 'success' && categoryItems.length > 0 ? (
          <div className="grid grid-cols-2 gap-gutter-sm sm:grid-cols-3 sm:gap-gutter-md lg:grid-cols-4 xl:grid-cols-7">
            {categoryItems.map((category, index) => (
              <Link
                key={category.id}
                to={`/catalog?group=${encodeURIComponent(category.slug)}`}
                className="group relative isolate flex aspect-[4/5] min-h-36 flex-col justify-between overflow-hidden bg-surface-container p-gutter-sm sm:p-gutter-md"
              >
                {category.image ? (
                  <ResilientImage
                    src={category.image}
                    alt={category.name}
                    fit="cover"
                    className="absolute inset-0 -z-10 transition-transform duration-700 group-hover:scale-105"
                    containerClassName="absolute inset-0 -z-10"
                  />
                ) : (
                  <span
                    aria-hidden="true"
                    className="absolute inset-0 -z-10 bg-[radial-gradient(ellipse_at_75%_20%,rgba(214,166,166,0.42),transparent_45%),linear-gradient(145deg,#f4efe8,#e7e2db)]"
                  />
                )}
                <span className="flex items-center justify-between">
                  <span className="font-brand text-label-md tracking-widest text-on-surface/75">
                    {String(index + 1).padStart(2, '0')}
                  </span>
                  <ArrowUpLeft aria-hidden="true" size={15} className="text-on-surface" />
                </span>
                <span className="bg-surface/90 px-2 py-2 font-title text-title-md leading-6 text-on-surface backdrop-blur-sm sm:text-title-lg">
                  {category.name}
                </span>
              </Link>
            ))}
          </div>
        ) : null}
      </section>

      <section className="border-y border-outline-variant bg-surface-white">
        <div className="container-editorial py-section lg:py-section-lg">
          <SectionHeading
            eyebrow="JUST ARRIVED"
            title="جدیدترین‌های فصل"
            description="تازه‌ترین محصولاتی که به کاتالوگ مدیسا اضافه شده‌اند."
            actionLabel="مشاهده همه"
            actionTo="/catalog?sort=newest"
          />

          {productsStatus === 'loading' ? (
            <div role="status" className="grid grid-cols-2 gap-gutter-sm sm:grid-cols-3 lg:grid-cols-4">
              {Array.from({ length: 4 }, (_, index) => <ProductCardSkeleton key={index} />)}
            </div>
          ) : null}

          {productsStatus === 'error' ? (
            <p role="alert" className="font-body text-body-md text-error">
              دریافت محصولات تازه انجام نشد. <Link className="underline" to="/catalog">مرور کاتالوگ</Link>
            </p>
          ) : null}

          {productsStatus === 'success' && newArrivals.length === 0 ? (
            <p className="font-body text-body-md text-on-surface-muted">
              در حال حاضر محصولی برای نمایش وجود ندارد.
            </p>
          ) : null}

          {productsStatus === 'success' && newArrivals.length > 0 ? (
            <ProductRail products={newArrivals} />
          ) : null}
        </div>
      </section>

      <section className="container-editorial py-section lg:py-section-lg">
        <div className="grid overflow-hidden border border-outline-variant bg-[#F4EFE8] lg:grid-cols-2">
          <div className="relative order-1 aspect-[16/9] overflow-hidden bg-surface-container lg:order-2 lg:aspect-auto lg:min-h-[360px]">
            <ResilientImage
              src={seasonalImage}
              alt="منتخبی از محصولات مدیسا"
              fit="cover"
              className="absolute inset-0"
              containerClassName="absolute inset-0"
            />
          </div>
          <div className="order-2 flex flex-col items-start justify-center gap-gutter-md p-gutter-lg sm:p-section lg:order-1 lg:p-section-lg">
            <span className="eyebrow">SEASONAL EDIT</span>
            <h2 className="editorial-title text-headline-lg-mobile leading-relaxed text-on-surface lg:text-headline-lg">
              ست شال، کیف و کلاه؛
              <br className="hidden sm:block" />
              هماهنگی در جزئیات
            </h2>
            <p className="max-w-lg font-body text-body-md leading-8 text-on-surface-muted">
              ترکیب رنگ‌ها و بافت‌ها را ببین و از میان محصولات موجود، همراه استایل خودت انتخاب کن.
            </p>
            <Link
              to="/catalog"
              className="link-editorial mt-gutter-xs text-on-surface"
            >
              کشف کالکشن
              <ArrowUpLeft aria-hidden="true" size={16} />
            </Link>
          </div>
        </div>
      </section>

      {bestsellersAvailable ? (
        <section
          id="bestsellers"
          className="border-y border-outline-variant bg-surface-container-low"
        >
          <div className="container-editorial py-section lg:py-section-lg">
            <SectionHeading
              eyebrow="CUSTOMER FAVORITES"
              title="پرفروش‌ترین‌های مدیسا"
              description="محصولات منتخب مجموعه پرفروش‌های مدیسا"
              actionLabel="مشاهده همه"
              actionTo="/catalog"
            />
            <ProductRail products={bestsellers} />
          </div>
        </section>
      ) : null}

      {productsStatus === 'success' && moreProducts.length > 0 ? (
        <section className="border-y border-outline-variant bg-surface-container-low">
          <div className="container-editorial py-section lg:py-section-lg">
            <SectionHeading
              eyebrow="MORE TO EXPLORE"
              title="انتخاب‌های بیشتر مدیسا"
              description="محصولات بیشتری از کاتالوگ فروشگاه را مرور کن."
              actionLabel="مرور کاتالوگ"
              actionTo="/catalog"
            />
            <ProductRail products={moreProducts} />
          </div>
        </section>
      ) : null}

      {featuredCategories.map((category) => (
        <section key={category.id} className="border-y border-outline-variant bg-surface-white">
          <div className="container-editorial py-section lg:py-section-lg">
            <SectionHeading
              eyebrow="SHOP BY CATEGORY"
              title={category.name}
              actionLabel="مشاهده همه"
              actionTo={`/catalog?group=${encodeURIComponent(category.slug)}`}
            />
            <ProductRail products={categoryProducts[category.slug] ?? []} />
          </div>
        </section>
      ))}

      <section id="brand-story" className="bg-primary py-section text-on-primary lg:py-section-lg">
        <div className="container-editorial grid gap-gutter-lg lg:grid-cols-12 lg:items-center">
          <div className="flex flex-col gap-gutter-md lg:col-span-8">
            <span className="font-brand text-label-md tracking-[0.24em] text-white/55">THE MEDISA STORY</span>
            <h2 className="editorial-title text-headline-lg-mobile text-on-primary lg:text-headline-lg">
              امضای استایل، از شال تا کیف و کلاه
            </h2>
            <p className="max-w-2xl font-body text-body-md leading-8 text-white/75 text-pretty">
              زیبایی در جزئیات، انتخاب آگاهانه و هماهنگی میان رنگ‌ها و بافت‌هاست.
              مدیسا فضایی برای پیدا کردن انتخاب‌هایی فراهم می‌کند که با سلیقه و سبک تو همراه‌اند.
            </p>
            <Link
              to="/catalog"
              className="mt-gutter-xs inline-flex min-h-12 w-fit items-center gap-gutter-sm border border-white/45 px-gutter-lg font-label text-label-md text-on-primary transition-colors hover:bg-white hover:text-primary"
            >
              مرور محصولات مدیسا
              <ArrowUpLeft aria-hidden="true" size={16} />
            </Link>
          </div>
          <span
            dir="ltr"
            className={cn(
              'font-brand text-[clamp(3rem,9vw,6rem)] leading-none tracking-[0.16em] text-white/15',
              'lg:col-span-4 lg:text-end',
            )}
          >
            MEDISA
          </span>
        </div>
      </section>
    </>
  )
}
