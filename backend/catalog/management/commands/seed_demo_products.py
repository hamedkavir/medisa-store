
from __future__ import annotations

import uuid
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.core.files.storage import default_storage
from django.db import transaction

from catalog.models import (
    Category,
    Product,
    ProductMedia,
    ProductPrimaryMedia,
    ProductVariant,
    create_product,
)
from inventory.models import StockMovement, Warehouse
from inventory.services import record_stock_movement


PRODUCTS = (
    {
        "category_name": "شال و روسری",
        "category_slug": "شال-و-روسری",
        "slug": "شال-نخی-صورتی",
        "name": "شال نخی صورتی",
        "sku": "MED-SCARF-001",
        "price": 490_000,
        "quantity": 8,
        "image": "01-pink-cotton-scarf.jpg",
        "description": "شال زنانه با رنگ صورتی ملایم؛ مناسب استفاده روزمره و استایل‌های متنوع.",
    },
    {
        "category_name": "شال و روسری",
        "category_slug": "شال-و-روسری",
        "slug": "روسری-ساتن-طرح‌دار",
        "name": "روسری ساتن طرح‌دار",
        "sku": "MED-SCARF-002",
        "price": 590_000,
        "quantity": 7,
        "image": "02-patterned-satin-scarf.jpg",
        "description": "روسری طرح‌دار با جلوه‌ای لطیف؛ مناسب استایل روزانه و رسمی.",
    },
    {
        "category_name": "شال و روسری",
        "category_slug": "شال-و-روسری",
        "slug": "شال-بافت-کرم",
        "name": "شال بافت کرم",
        "sku": "MED-SCARF-003",
        "price": 690_000,
        "quantity": 6,
        "image": "03-beige-knit-scarf.jpg",
        "description": "شال بافت کرم‌رنگ با ظاهری ساده و هماهنگ با رنگ‌های خنثی.",
    },
    {
        "category_name": "کیف زنانه",
        "category_slug": "کیف-زنانه",
        "slug": "کیف-دوشی-مشکی",
        "name": "کیف دوشی مشکی",
        "sku": "MED-BAG-001",
        "price": 1_490_000,
        "quantity": 5,
        "image": "04-black-shoulder-bag.jpg",
        "description": "کیف دوشی مشکی با طراحی ساده؛ مناسب استفاده روزمره.",
    },
    {
        "category_name": "کیف زنانه",
        "category_slug": "کیف-زنانه",
        "slug": "کیف-دستی-کرم",
        "name": "کیف دستی کرم",
        "sku": "MED-BAG-002",
        "price": 1_690_000,
        "quantity": 4,
        "image": "05-cream-handbag.jpg",
        "description": "کیف دستی کرم‌رنگ با ظاهر مینیمال و کاربردی.",
    },
    {
        "category_name": "کیف زنانه",
        "category_slug": "کیف-زنانه",
        "slug": "کیف-کراس‌بادی-قهوه‌ای",
        "name": "کیف کراس‌بادی قهوه‌ای",
        "sku": "MED-BAG-003",
        "price": 1_390_000,
        "quantity": 6,
        "image": "06-brown-crossbody-bag.jpg",
        "description": "کیف کراس‌بادی قهوه‌ای برای همراه داشتن وسایل ضروری روزانه.",
    },
    {
        "category_name": "کلاه زنانه",
        "category_slug": "کلاه-زنانه",
        "slug": "کلاه-بافت-زرشکی",
        "name": "کلاه بافت زرشکی",
        "sku": "MED-HAT-001",
        "price": 490_000,
        "quantity": 8,
        "image": "07-burgundy-knit-beanie.jpg",
        "description": "کلاه بافت زرشکی با رنگی شاخص برای استایل روزهای خنک.",
    },
    {
        "category_name": "کلاه زنانه",
        "category_slug": "کلاه-زنانه",
        "slug": "کلاه-کپ-مشکی",
        "name": "کلاه کپ مشکی",
        "sku": "MED-HAT-002",
        "price": 390_000,
        "quantity": 10,
        "image": "08-black-baseball-cap.jpg",
        "description": "کلاه کپ مشکی با طراحی ساده و قابل‌استفاده در استایل روزمره.",
    },
    {
        "category_name": "پوشاک زنانه",
        "category_slug": "پوشاک-زنانه",
        "slug": "مانتو-کتی-کرم",
        "name": "مانتو کتی کرم",
        "sku": "MED-CLOTH-001",
        "price": 2_490_000,
        "quantity": 4,
        "image": "09-beige-short-coat.jpg",
        "description": "مانتو کتی کرم‌رنگ با ظاهری مرتب و مناسب استایل نیمه‌رسمی.",
    },
    {
        "category_name": "پوشاک زنانه",
        "category_slug": "پوشاک-زنانه",
        "slug": "شومیز-سفید",
        "name": "شومیز سفید",
        "sku": "MED-CLOTH-002",
        "price": 1_290_000,
        "quantity": 6,
        "image": "10-cream-womens-blouse.jpg",
        "description": "شومیز روشن با طراحی ساده برای ترکیب با آیتم‌های مختلف پوشاک.",
    },
    {
        "category_name": "زیورآلات و اکسسوری",
        "category_slug": "زیورآلات-و-اکسسوری",
        "slug": "گردنبند-طلایی-مینیمال",
        "name": "گردنبند طلایی مینیمال",
        "sku": "MED-ACC-001",
        "price": 590_000,
        "quantity": 8,
        "image": "11-gold-pendant-necklace.jpg",
        "description": "گردنبند با طراحی مینیمال و رنگ طلایی؛ مناسب استفاده روزانه.",
    },
    {
        "category_name": "زیورآلات و اکسسوری",
        "category_slug": "زیورآلات-و-اکسسوری",
        "slug": "دستبند-ظریف-طلایی",
        "name": "دستبند ظریف طلایی",
        "sku": "MED-ACC-002",
        "price": 490_000,
        "quantity": 8,
        "image": "12-gold-delicate-bracelet.jpg",
        "description": "دستبند ظریف با ظاهر ساده و رنگ طلایی.",
    },
    {
        "category_name": "زیورآلات و اکسسوری",
        "category_slug": "زیورآلات-و-اکسسوری",
        "slug": "گوشواره-حلقه‌ای-طلایی",
        "name": "گوشواره حلقه‌ای طلایی",
        "sku": "MED-ACC-003",
        "price": 390_000,
        "quantity": 10,
        "image": "13-gold-hoop-earrings.jpg",
        "description": "گوشواره حلقه‌ای طلایی با طراحی ساده و کلاسیک.",
    },
    {
        "category_name": "عینک و کمربند",
        "category_slug": "عینک-و-کمربند",
        "slug": "عینک-آفتابی-زنانه",
        "name": "عینک آفتابی زنانه",
        "sku": "MED-STYLE-001",
        "price": 790_000,
        "quantity": 6,
        "image": "14-tortoiseshell-sunglasses.jpg",
        "description": "عینک آفتابی زنانه با فریم طرح‌دار و ظاهر کلاسیک.",
    },
    {
        "category_name": "عینک و کمربند",
        "category_slug": "عینک-و-کمربند",
        "slug": "کمربند-مشکی",
        "name": "کمربند مشکی",
        "sku": "MED-STYLE-002",
        "price": 690_000,
        "quantity": 7,
        "image": "15-black-leather-belt.jpg",
        "description": "کمربند مشکی با طراحی ساده برای تکمیل استایل.",
    },
)


class Command(BaseCommand):
    help = "Seed approved MEDISA demo products, images and opening stock."

    def add_arguments(self, parser):
        group = parser.add_mutually_exclusive_group()
        group.add_argument(
            "--apply",
            action="store_true",
            help="Apply the seed data to the database.",
        )
        group.add_argument(
            "--dry-run",
            action="store_true",
            help="Validate and show the plan without writing data (default).",
        )

    @property
    def assets_dir(self):
     return (
        Path(settings.BASE_DIR)
        / "seed_assets"
        / "medisa_products"
    )

    def handle(self, *args, **options):
        self._validate_manifest()
        self._validate_images()

        if not options["apply"]:
            self._show_plan()
            return

        created_products = 0
        reused_products = 0
        created_images = 0
        created_movements = 0
        stored_files = []

        try:
            with transaction.atomic():
                warehouse = self._get_warehouse()
                categories = self._get_categories()

                for item in PRODUCTS:
                    product, variant, created = self._get_or_create_product(
                        item,
                        categories[item["category_slug"]],
                    )

                    if created:
                        created_products += 1
                    else:
                        reused_products += 1

                    media, media_created = self._get_or_create_image(
                        product,
                        item,
                        stored_files,
                    )

                    if media_created:
                        created_images += 1

                    self._ensure_primary_registry(product, media)

                    _, movement_created = record_stock_movement(
                        warehouse=warehouse,
                        product_variant=variant,
                        stock_condition=StockMovement.StockCondition.SELLABLE,
                        movement_type=StockMovement.MovementType.OPENING,
                        quantity_delta=item["quantity"],
                        idempotency_key=uuid.uuid5(
                            uuid.NAMESPACE_URL,
                            f"medisa-demo-products-v1:{item['sku']}:opening",
                        ),
                        reason="موجودی اولیه محصولات نمونه مدیسا",
                        actor=None,
                    )

                    if movement_created:
                        created_movements += 1

        except Exception as exc:
            # File storage is not rolled back with the database transaction.
            for stored_name in stored_files:
                default_storage.delete(stored_name)

            raise CommandError(
                f"Seed failed; database transaction was rolled back: {exc}"
            ) from exc

        self.stdout.write(self.style.SUCCESS("Seed completed successfully."))
        self.stdout.write(f"New products: {created_products}")
        self.stdout.write(f"Reused products: {reused_products}")
        self.stdout.write(f"New images: {created_images}")
        self.stdout.write(f"New stock movements: {created_movements}")
        self.stdout.write("Unrelated existing products were not modified.")

    def _validate_manifest(self):
        for key in ("slug", "sku", "image"):
            values = [item[key] for item in PRODUCTS]
            if len(values) != len(set(values)):
                raise CommandError(f"Duplicate {key} in seed manifest.")

    def _validate_images(self):
        missing = [
            item["image"]
            for item in PRODUCTS
            if not (self.assets_dir / item["image"]).is_file()
        ]

        if missing:
            raise CommandError(
                f"Missing images in {self.assets_dir}: {', '.join(missing)}"
            )

    def _show_plan(self):
        self.stdout.write(
            self.style.WARNING(
                "DRY RUN: no database or media changes will be made."
            )
        )
        self.stdout.write(f"Image directory: {self.assets_dir}")
        self.stdout.write(f"Products planned: {len(PRODUCTS)}")
        self.stdout.write("Products:")

        for item in PRODUCTS:
            self.stdout.write(
                f"  {item['name']} | {item['sku']} | "
                f"{item['price']:,} تومان | موجودی: {item['quantity']}"
            )

        self.stdout.write(
            "After reviewing, use --apply to write the data."
        )

    def _get_warehouse(self):
        warehouses = Warehouse.objects.filter(
            is_active=True,
            is_default=True,
        )

        if warehouses.count() != 1:
            raise CommandError(
                "Expected exactly one active default warehouse."
            )

        return warehouses.get()

    def _get_categories(self):
        categories = {}

        category_items = {
            (item["category_slug"], item["category_name"])
            for item in PRODUCTS
        }

        for slug, name in sorted(category_items):
            category, created = Category.objects.get_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "is_active": True,
                },
            )

            if not created and (
                category.name != name or not category.is_active
            ):
                raise CommandError(
                    f"Category {slug} exists with different or inactive data."
                )

            categories[slug] = category

        return categories

    def _get_or_create_product(self, item, category):
        product = Product.objects.filter(slug=item["slug"]).first()

        variant = (
            ProductVariant.objects
            .filter(sku__iexact=item["sku"])
            .select_related("product")
            .first()
        )

        if product is None and variant is None:
            product, variant = create_product(
                product_data={
                    "slug": item["slug"],
                    "name": item["name"],
                    "description": item["description"],
                    "base_price_toman": item["price"],
                    "is_active": True,
                    "is_published": True,
                },
                first_variant_data={
                    "sku": item["sku"],
                    "name": "مدل استاندارد",
                    "price_override_toman": None,
                    "is_active": True,
                },
                categories=[category],
            )
            return product, variant, True

        if product is None or variant is None:
            raise CommandError(
                f"Partial product/SKU conflict for {item['slug']}."
            )

        if variant.product_id != product.pk:
            raise CommandError(
                f"SKU {item['sku']} belongs to another product."
            )

        product_matches = (
            product.name == item["name"]
            and product.description == item["description"]
            and product.base_price_toman == item["price"]
            and product.is_active
            and product.is_published
        )

        variant_matches = (
            variant.name == "مدل استاندارد"
            and variant.price_override_toman is None
            and variant.is_active
        )

        if not product_matches or not variant_matches:
            raise CommandError(
                f"Existing product {item['slug']} differs from seed data. "
                "It will not be overwritten."
            )

        if not product.categories.filter(pk=category.pk).exists():
            raise CommandError(
                f"Product {item['slug']} is not linked to expected category."
            )

        return product, variant, False

    def _get_or_create_image(self, product, item, stored_files):
        media = ProductMedia.objects.filter(
            product=product,
            is_primary=True,
        ).first()

        if media:
            if Path(media.image.name).name != item["image"]:
                raise CommandError(
                    f"Product {product.slug} already has another primary image."
                )

            return media, False

        if ProductMedia.objects.filter(product=product).exists():
            raise CommandError(
                f"Product {product.slug} has gallery images but no primary image."
            )

        media = ProductMedia(
            product=product,
            alt_text=item["name"],
            position=0,
            is_primary=True,
        )

        image_path = self.assets_dir / item["image"]

        with image_path.open("rb") as image_file:
            media.image.save(
                item["image"],
                File(image_file),
                save=False,
            )

        stored_files.append(media.image.name)
        media.save()

        return media, True

    def _ensure_primary_registry(self, product, media):
        registry = ProductPrimaryMedia.objects.filter(
            product=product
        ).first()

        if registry is None:
            ProductPrimaryMedia.objects.create(
                product=product,
                product_media=media,
                variant_media=None,
            )
            return

        if (
            registry.product_media_id != media.pk
            or registry.variant_media_id is not None
        ):
            raise CommandError(
                f"Primary media registry conflict for {product.slug}."
            )
