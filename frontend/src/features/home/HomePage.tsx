import { useEffect, useState } from 'react'
import { ArrowUpLeft } from 'lucide-react'
import { Link } from 'react-router'
import { cn } from '@/shared/lib/cn'
import { ResilientImage } from '@/shared/ui/ResilientImage'
import { listProducts } from '@/shared/lib/storefront-api'
import type { CatalogProduct } from '@/features/catalog/types'
import { ProductCard, ProductCardSkeleton } from '@/features/catalog/components/ProductCard'
import { api } from '@/shared/lib/api'
import { formatToman } from '@/shared/lib/format'

type HomeProduct = CatalogProduct & {
  category?: { label: string; group?: string }
  gallery?: Array<{ id: string; src: string; alt: string }>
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
  actionLabel: string
  actionTo: string
}) {
  return (
    <div className="mb-gutter-lg flex flex-col gap-gutter-sm sm:flex-row sm:items-end sm:justify-between">
      <div className="flex max-w-2xl flex-col gap-gutter-sm">
        <span className="eyebrow">{eyebrow}</span>
        <h2 className="editorial-title text-headline-lg-mobile text-on-surface lg:text-headline-lg">
          {title}
        </h2>
        {description ? (
          <p className="max-w-prose font-body text-body-md text-on-surface-muted text-pretty">
            {description}
          </p>
        ) : null}
      </div>
      <Link to={actionTo} className="link-editorial w-fit shrink-0 text-on-surface">
        {actionLabel}
        <ArrowUpLeft aria-hidden="true" size={15} />
      </Link>
    </div>
  )
}

export function HomePage() {
  const [products, setProducts] = useState<HomeProduct[]>([])
  const [productsStatus, setProductsStatus] = useState<'loading' | 'success' | 'error'>('loading')
  const [categories, setCategories] = useState<Array<{ id: string; slug: string; name: string }>>([])
  const [categoriesStatus, setCategoriesStatus] = useState<'loading' | 'success' | 'error'>('loading')
  const [categoryProducts, setCategoryProducts] = useState<Record<string, HomeProduct[]>>({})

  useEffect(() => {
    let active = true
    listProducts(new URLSearchParams({ sort: 'newest' }))
      .then((items) => {
        if (active) {
          setProducts(items.filter((product) => product.image).slice(0, 12))
          setProductsStatus('success')
        }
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
    api<Array<{ id: string; slug: string; name: string }>>('/catalog/categories/', { guest: false })
      .then((items) => {
        if (active) {
          setCategories(items)
          setCategoriesStatus('success')
        }
      })
      .catch(() => {
        if (active) {
          setCategories([])
          setCategoriesStatus('error')
        }
      })
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    if (!categories.length) return

    let active = true
    Promise.all(categories.map(async (category) => {
      const items = await listProducts(new URLSearchParams({ category: category.slug, sort: 'newest' }))
        .catch(() => [] as HomeProduct[])
      return [category.slug, items.filter((product) => product.image).slice(0, 4)] as const
    })).then((entries) => {
      if (active) setCategoryProducts(Object.fromEntries(entries))
    })
    return () => {
      active = false
    }
  }, [categories])

  const heroImages = products.filter((product) => product.image).slice(0, 3)
  const scarfCategory = categories.find((category) => /شال|روسری/.test(category.name))
  const scarfFeature = scarfCategory ? categoryProducts[scarfCategory.slug]?.[0] : undefined
  const heroProduct = scarfFeature?.image ? scarfFeature : heroImages[0]
  const heroDetailImage = scarfFeature?.gallery?.find((image) => image.src !== scarfFeature.image)
  const heroSecondary = scarfFeature?.image
    ? heroDetailImage
      ? { image: heroDetailImage.src, title: heroDetailImage.alt || scarfFeature.title }
      : undefined
    : heroImages[1]
  const categoryItems = [
    ...categories.map((category) => ({
      id: category.id,
      label: category.name,
      to: `/catalog?group=${encodeURIComponent(category.slug)}`,
      image:
        categoryProducts[category.slug]?.[0]?.image ??
        products.find((product) => product.category?.group === category.slug)?.image ??
        undefined,
    })),
  ]
  const newArrivals = products.slice(0, 4)
  const moreProducts = products.slice(4, 8)

  return (
    <>
      <section className="overflow-hidden border-b border-outline-variant bg-surface-container-low">
        <div className="container-editorial grid items-center gap-gutter-md py-5 sm:py-7 lg:grid-cols-12 lg:gap-gutter-xl lg:py-8">
          <div className="order-2 flex flex-col items-start gap-gutter-sm lg:order-1 lg:col-span-7 lg:py-gutter-md">
            <span className="eyebrow hidden sm:block">MEDISA / STYLE</span>
            <h1 className="editorial-title text-[22px] leading-8 text-on-surface sm:text-headline-lg-mobile lg:text-display-lg">
              استایل تو،
              <br className="hidden sm:block" />
              امضای تو
            </h1>
            <p className="max-w-md font-body text-body-md leading-7 text-on-surface-muted text-pretty lg:text-body-lg">
              پوشاک و اکسسوری زنانه برای انتخابی که امضای خودت را دارد.
            </p>
            <div className="flex flex-wrap items-center gap-gutter-md">
              <Link
                to="/catalog?sort=newest"
                className="inline-flex h-12 items-center gap-gutter-sm rounded-full bg-primary px-gutter-lg font-label text-label-md text-on-primary transition-colors hover:bg-dusty-pink-deep sm:px-gutter-xl"
              >
                دیدن محصولات تازه
                <ArrowUpLeft aria-hidden="true" size={16} />
              </Link>
              <a href="#categories" className="link-editorial text-on-surface">
                مرور دسته‌بندی‌ها
              </a>
            </div>
          </div>

          <div className="order-1 lg:order-2 lg:col-span-5">
            {productsStatus === 'loading' ? (
              <div role="status" aria-label="در حال بارگذاری تصویر محصولات" className="mx-auto h-[250px] w-full animate-pulse bg-surface-container sm:h-[360px] sm:max-w-[400px] lg:h-[420px] lg:max-w-none" />
            ) : heroProduct ? (
              <div className="relative mx-auto h-[250px] w-full overflow-hidden bg-surface-container sm:h-[360px] sm:max-w-[400px] lg:h-[420px] lg:max-w-none">
                <div className={cn('absolute inset-y-0 start-0 overflow-hidden', heroSecondary ? 'w-[74%]' : 'w-full')}>
                  <ResilientImage src={heroProduct.image} alt={heroProduct.title} fit="cover" />
                </div>
                {heroSecondary ? (
                  <div className="absolute bottom-0 end-0 z-10 hidden w-[30%] overflow-hidden border-4 border-surface sm:block">
                    <div className="aspect-[3/4] overflow-hidden bg-surface-container">
                      <ResilientImage src={heroSecondary.image} alt={heroSecondary.title} fit="contain" />
                    </div>
                  </div>
                ) : null}
                <div className="absolute end-3 top-3 hidden w-48 flex-col gap-gutter-xs bg-surface/95 p-gutter-sm sm:flex">
                  <p className="font-title text-title-md text-on-surface">{heroProduct.title}</p>
                  <p className="font-label text-label-sm text-on-surface-muted">{formatToman(heroProduct.price)}</p>
                  <Link to={`/product/${heroProduct.slug}`} className="link-editorial mt-gutter-xs text-on-surface">
                    مشاهده
                    <ArrowUpLeft aria-hidden="true" size={13} />
                  </Link>
                </div>
              </div>
            ) : (
              <div className="mx-auto flex h-[250px] w-full flex-col justify-between bg-surface-container p-gutter-md sm:h-[360px] sm:max-w-[400px] lg:h-[420px] lg:max-w-none lg:p-gutter-lg">
                <span className="eyebrow">MEDISA / STYLE</span>
                <div className="flex flex-col gap-gutter-sm">
                  <p className="font-headline text-headline-md text-on-surface">استایل تو، امضای تو</p>
                  <p className="max-w-sm font-body text-body-md text-on-surface-muted">برای دیدن انتخاب‌های موجود، کاتالوگ مدیسا را مرور کن.</p>
                  <Link to="/catalog" className="link-editorial w-fit text-on-surface">مرور محصولات <ArrowUpLeft aria-hidden="true" size={15} /></Link>
                </div>
              </div>
            )}
          </div>
        </div>
      </section>

      <section id="categories" className="container-editorial py-8 lg:py-10">
        <SectionHeading
          eyebrow="خرید بر اساس دسته"
          title="از کجا شروع کنیم؟"
          description="دسته‌های موجود فروشگاه را مستقیم مرور کن."
          actionLabel="همه محصولات"
          actionTo="/catalog"
        />
        <div className="grid grid-cols-2 gap-gutter-sm sm:grid-cols-3 sm:gap-gutter-md lg:grid-cols-6 lg:gap-gutter-sm">
          {categoriesStatus === 'loading' ? Array.from({ length: 6 }, (_, index) => <div key={index} aria-hidden="true" className="min-h-40 animate-pulse bg-surface-container sm:min-h-48 lg:min-h-[230px]" />) : null}
          {categoriesStatus === 'error' ? <p role="alert" className="col-span-full font-body text-body-md text-on-surface-muted">دریافت دسته‌بندی‌ها انجام نشد. <Link className="underline" to="/catalog">مرور همه محصولات</Link></p> : null}
          {categoriesStatus === 'success' && categoryItems.length === 0 ? <p className="col-span-full font-body text-body-md text-on-surface-muted">در حال حاضر دسته‌ای برای نمایش وجود ندارد.</p> : null}
          {categoriesStatus === 'success' && categoryItems.map((category, index) => (
            <Link
              key={category.id}
              to={category.to}
              className={cn(
                'group relative isolate flex min-h-40 flex-col justify-between overflow-hidden bg-surface-container p-gutter-xs transition-colors sm:min-h-48 sm:p-gutter-sm lg:min-h-[230px]',
              )}
            >
              {category.image ? (
                <>
                  <ResilientImage
                    src={category.image}
                    alt={category.label}
                    fit="cover"
                    className="absolute inset-0 transition-transform duration-700 group-hover:scale-[1.035]"
                  />
                  <span aria-hidden="true" className="absolute inset-x-0 bottom-0 z-0 h-28 bg-gradient-to-t from-surface/95 via-surface/65 to-transparent" />
                </>
              ) : <span aria-hidden="true" className="absolute inset-0 -z-0 bg-[radial-gradient(ellipse_at_78%_24%,rgba(214,166,166,0.32),transparent_44%),linear-gradient(135deg,#f4efe8,#ebe5dc)]" />}
              <span className="relative z-10 flex items-center justify-between">
                <span className={cn('font-brand text-[12px] tracking-[0.18em]', category.image ? 'text-on-surface/70' : 'text-on-surface-muted')}>
                  {String(index + 1).padStart(2, '0')}
                </span>
                <ArrowUpLeft
                  aria-hidden="true"
                  size={15}
                  className="text-on-surface-muted transition-transform duration-200 group-hover:-translate-x-0.5 group-hover:-translate-y-0.5"
                />
              </span>
              <span className={cn('relative z-10 mt-gutter-xl font-headline text-title-lg text-on-surface transition-colors group-hover:text-dusty-pink-deep sm:text-headline-md', category.image && 'bg-surface/90 px-gutter-sm py-1 backdrop-blur-sm')}>
                {category.label}
              </span>
            </Link>
          ))}
        </div>
      </section>

      <section className="border-y border-outline-variant bg-surface-white">
        <div className="container-editorial py-8 lg:py-10">
          <SectionHeading
            eyebrow="تازه رسیده"
            title="تازه‌های مدیسا"
            description="جدیدترین محصولات فروشگاه، با قیمت و جزئیات واقعی."
            actionLabel="مشاهده همه"
            actionTo="/catalog?sort=newest"
          />
          {productsStatus === 'loading' ? (
            <div role="status" className="grid grid-cols-2 gap-x-gutter-sm gap-y-gutter-md md:grid-cols-3 lg:grid-cols-4 lg:gap-x-gutter-md">
              {Array.from({ length: 4 }, (_, index) => <ProductCardSkeleton key={index} />)}
            </div>
          ) : null}
          {productsStatus === 'error' ? (
            <p role="alert" className="font-body text-body-md text-error">
              دریافت محصولات تازه انجام نشد. <Link className="underline" to="/catalog">مرور کاتالوگ</Link>
            </p>
          ) : null}
          {productsStatus === 'success' && newArrivals.length === 0 ? (
            <p className="font-body text-body-md text-on-surface-muted">در حال حاضر محصولی برای نمایش وجود ندارد.</p>
          ) : null}
          {productsStatus === 'success' && newArrivals.length > 0 ? (
            <div className="grid grid-cols-2 gap-x-gutter-sm gap-y-gutter-md md:grid-cols-3 lg:grid-cols-4 lg:gap-x-gutter-md">
              {newArrivals.map((product) => <ProductCard key={product.id} product={product} />)}
            </div>
          ) : null}
        </div>
      </section>

      {productsStatus === 'success' && moreProducts.length > 0 ? (
      <section className="border-y border-outline-variant bg-surface-container-low">
        <div className="container-editorial py-8 lg:py-10">
          <SectionHeading
            eyebrow="ادامهٔ کاتالوگ"
            title="محصولات بیشتر"
            actionLabel="مرور کاتالوگ"
            actionTo="/catalog"
          />
          <div className="grid grid-cols-2 gap-x-gutter-sm gap-y-gutter-md md:grid-cols-3 lg:grid-cols-4 lg:gap-x-gutter-md">
            {moreProducts.map((product) => <ProductCard key={product.id} product={product} />)}
          </div>
        </div>
      </section>
      ) : null}

      <section id="brand-story" className="border-t border-outline-variant bg-surface-container">
        <div className="container-editorial py-12 lg:py-16">
          <div className="grid gap-gutter-lg lg:grid-cols-12 lg:items-center">
            <div className="flex flex-col gap-gutter-md lg:col-span-8">
              <h2 className="editorial-title text-headline-lg-mobile text-on-surface lg:text-headline-lg">
                مدیسا؛ استایل تو، امضای تو
              </h2>
              <p className="max-w-prose font-body text-body-md leading-8 text-on-surface-muted text-pretty">
                پوشاک و اکسسوری زنانه را بر اساس سلیقه و نیازت از میان محصولات فروشگاه انتخاب کن.
              </p>
            </div>
            <span dir="ltr" className="font-brand text-[clamp(2.5rem,7vw,5rem)] leading-none tracking-[0.14em] text-on-surface/15 lg:col-span-4 lg:text-end">
              MEDISA
            </span>
          </div>
        </div>
      </section>

      <section className="bg-primary py-12 text-on-primary lg:py-14">
        <div className="container-editorial grid items-end gap-gutter-lg lg:grid-cols-12">
          <div className="lg:col-span-8">
            <h2 className={cn('editorial-title mt-gutter-md text-headline-lg-mobile text-on-primary lg:text-display-lg')}>
              استایل خودت را انتخاب کن
            </h2>
            <p className="mt-gutter-sm max-w-xl font-body text-body-md text-on-primary/60">
              کاتالوگ مدیسا را ببین و انتخاب‌های تازه را برای استایل بعدی‌ات پیدا کن.
            </p>
          </div>
          <div className="lg:col-span-4 lg:justify-self-end">
            <Link
              to="/catalog"
              className="inline-flex h-14 items-center gap-gutter-sm border border-on-primary/40 px-gutter-xl font-label text-label-lg text-on-primary transition-colors hover:bg-on-primary hover:text-primary"
            >
              شروع خرید
              <ArrowUpLeft aria-hidden="true" size={16} />
            </Link>
          </div>
        </div>
      </section>
    </>
  )
}
