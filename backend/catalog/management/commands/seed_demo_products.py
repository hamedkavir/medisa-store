
from __future__ import annotations

import uuid
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand, CommandError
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


# 50 MEDISA demo products.
# Prices are in toman.
# Product images are optional and defined in IMAGE_BY_SKU.

PRODUCT_ROWS = (
    # Scarves
    ("شال نخی صورتی", "شال و روسری", "MED-SCARF-001", 490_000, 8, "شال زنانه با رنگ صورتی ملایم؛ مناسب استفاده روزمره."),
    ("روسری ساتن طرح‌دار", "شال و روسری", "MED-SCARF-002", 590_000, 7, "روسری طرح‌دار با جلوه‌ای لطیف."),
    ("شال بافت کرم", "شال و روسری", "MED-SCARF-003", 690_000, 6, "شال بافت کرم‌رنگ با ظاهری ساده."),
    ("روسری ابریشم سبز", "شال و روسری", "MED-SCARF-004", 890_000, 5, "روسری سبز با جلوه‌ای ظریف."),
    ("شال لینن شیری", "شال و روسری", "MED-SCARF-005", 750_000, 9, "شال لینن روشن و سبک."),
    ("روسری قواره بزرگ آجری", "شال و روسری", "MED-SCARF-006", 820_000, 6, "روسری قواره بزرگ با رنگ آجری."),
    ("شال پلیسه طوسی", "شال و روسری", "MED-SCARF-007", 640_000, 8, "شال پلیسه طوسی با بافت سبک."),
    ("روسری مینیمال مشکی", "شال و روسری", "MED-SCARF-008", 710_000, 7, "روسری مشکی ساده و کاربردی."),

    # Bags
    ("کیف دوشی مشکی", "کیف زنانه", "MED-BAG-001", 1_490_000, 5, "کیف دوشی مشکی با طراحی ساده."),
    ("کیف دستی کرم", "کیف زنانه", "MED-BAG-002", 1_690_000, 4, "کیف دستی کرم‌رنگ با ظاهر مینیمال."),
    ("کیف کراس‌بادی قهوه‌ای", "کیف زنانه", "MED-BAG-003", 1_390_000, 6, "کیف کراس‌بادی قهوه‌ای."),
    ("کیف باگت زرشکی", "کیف زنانه", "MED-BAG-004", 1_890_000, 4, "کیف باگت زرشکی با طراحی مدرن."),
    ("کیف دستی حصیری", "کیف زنانه", "MED-BAG-005", 1_590_000, 5, "کیف حصیری سبک."),
    ("کیف هلالی شیری", "کیف زنانه", "MED-BAG-006", 1_790_000, 4, "کیف هلالی شیری با فرم مینیمال."),
    ("کیف زنجیردار مشکی", "کیف زنانه", "MED-BAG-007", 2_190_000, 3, "کیف مشکی زنجیردار."),

    # Hats
    ("کلاه بافت زرشکی", "کلاه زنانه", "MED-HAT-001", 490_000, 8, "کلاه بافت زرشکی."),
    ("کلاه کپ مشکی", "کلاه زنانه", "MED-HAT-002", 390_000, 10, "کلاه کپ مشکی با طراحی ساده."),
    ("کلاه باکت کرم", "کلاه زنانه", "MED-HAT-003", 590_000, 7, "کلاه باکت کرم‌رنگ."),
    ("کلاه لبه‌دار قهوه‌ای", "کلاه زنانه", "MED-HAT-004", 690_000, 5, "کلاه لبه‌دار قهوه‌ای."),

    # Clothing
    ("مانتو کتی کرم", "پوشاک زنانه", "MED-CLOTH-001", 2_490_000, 4, "مانتو کتی کرم‌رنگ."),
    ("شومیز سفید", "پوشاک زنانه", "MED-CLOTH-002", 1_290_000, 6, "شومیز روشن با طراحی ساده."),
    ("مانتو لینن زیتونی", "پوشاک زنانه", "MED-CLOTH-003", 2_290_000, 5, "مانتو لینن زیتونی."),
    ("شلوار پارچه‌ای مشکی", "پوشاک زنانه", "MED-CLOTH-004", 1_690_000, 7, "شلوار پارچه‌ای مشکی."),
    ("کت کوتاه طوسی", "پوشاک زنانه", "MED-CLOTH-005", 2_890_000, 3, "کت کوتاه طوسی."),
    ("دامن میدی کرم", "پوشاک زنانه", "MED-CLOTH-006", 1_590_000, 5, "دامن میدی کرم‌رنگ."),
    ("بافت یقه‌گرد شیری", "پوشاک زنانه", "MED-CLOTH-007", 1_790_000, 6, "پلیور بافت شیری."),
    ("بارانی کوتاه بژ", "پوشاک زنانه", "MED-CLOTH-008", 3_490_000, 3, "بارانی کوتاه بژ."),
    ("تاپ مشکی", "پوشاک زنانه", "MED-CLOTH-009", 790_000, 8, "تاپ مشکی ساده."),
    ("پیراهن گل‌دار", "پوشاک زنانه", "MED-CLOTH-010", 2_190_000, 4, "پیراهن زنانه با طرح گل‌دار."),
    ("جلیقه لینن کرم", "پوشاک زنانه", "MED-CLOTH-011", 1_490_000, 5, "جلیقه لینن کرم."),
    ("هودی طوسی روشن", "پوشاک زنانه", "MED-CLOTH-012", 1_890_000, 6, "هودی طوسی روشن."),

    # Jewelry
    ("گردنبند طلایی مینیمال", "زیورآلات و اکسسوری", "MED-ACC-001", 590_000, 8, "گردنبند مینیمال طلایی."),
    ("دستبند ظریف طلایی", "زیورآلات و اکسسوری", "MED-ACC-002", 490_000, 8, "دستبند ظریف طلایی."),
    ("گوشواره حلقه‌ای طلایی", "زیورآلات و اکسسوری", "MED-ACC-003", 390_000, 10, "گوشواره حلقه‌ای طلایی."),
    ("گوشواره مرواریدی", "زیورآلات و اکسسوری", "MED-ACC-004", 540_000, 7, "گوشواره مرواریدی ظریف."),
    ("انگشتر استیل طلایی", "زیورآلات و اکسسوری", "MED-ACC-005", 450_000, 9, "انگشتر استیل طلایی."),
    ("گردنبند مروارید", "زیورآلات و اکسسوری", "MED-ACC-006", 690_000, 5, "گردنبند مرواریدی."),
    ("گیره مو صدفی", "زیورآلات و اکسسوری", "MED-ACC-007", 220_000, 12, "گیره موی صدفی."),
    ("ست دستبند مینیمال", "زیورآلات و اکسسوری", "MED-ACC-008", 620_000, 6, "ست دستبند مینیمال."),

    # Accessories
    ("عینک آفتابی زنانه", "عینک و کمربند", "MED-STYLE-001", 790_000, 6, "عینک آفتابی زنانه."),
    ("کمربند مشکی", "عینک و کمربند", "MED-STYLE-002", 690_000, 7, "کمربند مشکی ساده."),
    ("عینک فریم عسلی", "عینک و کمربند", "MED-STYLE-003", 890_000, 5, "عینک فریم عسلی."),
    ("کمربند باریک قهوه‌ای", "عینک و کمربند", "MED-STYLE-004", 590_000, 8, "کمربند باریک قهوه‌ای."),
    ("جاکلیدی چرمی", "عینک و کمربند", "MED-STYLE-005", 290_000, 10, "جاکلیدی چرمی."),
    ("کیف پول کوچک کرم", "عینک و کمربند", "MED-STYLE-006", 790_000, 5, "کیف پول کوچک کرم."),
    ("اسکرانچی ساتن", "عینک و کمربند", "MED-STYLE-007", 160_000, 15, "کش موی ساتن."),
    ("جوراب ساق‌دار سفید", "عینک و کمربند", "MED-STYLE-008", 120_000, 20, "جوراب ساق‌دار سفید."),
    ("کیف لوازم آرایش", "عینک و کمربند", "MED-STYLE-009", 490_000, 8, "کیف کوچک لوازم آرایش."),
    ("بند عینک ظریف", "عینک و کمربند", "MED-STYLE-010", 250_000, 12, "بند عینک ظریف."),
    ("کیف کارت چرمی قهوه‌ای", "عینک و کمربند", "MED-STYLE-011", 390_000, 9, "کیف کارت چرمی قهوه‌ای با طراحی ساده."),
)

LEGACY_OPENING_STOCK_SKUS = frozenset({
    "MED-SCARF-001",
    "MED-SCARF-002",
    "MED-SCARF-003",
    "MED-BAG-001",
    "MED-BAG-002",
    "MED-BAG-003",
    "MED-HAT-001",
    "MED-HAT-002",
    "MED-CLOTH-001",
    "MED-CLOTH-002",
    "MED-ACC-001",
    "MED-ACC-002",
    "MED-ACC-003",
    "MED-STYLE-001",
    "MED-STYLE-002",
})
LEGACY_PRIMARY_IMAGE_NAMES = {
    "MED-CLOTH-001": "09-beige-short-coat.jpg",
    "MED-STYLE-001": "14-tortoiseshell-sunglasses.jpg",
    "MED-STYLE-002": "15-black-leather-belt.jpg",
}

IMAGE_BY_SKU = {
    # Scarves
    "MED-SCARF-001": "01-pink-cotton-scarf.jpg",
    "MED-SCARF-002": "02-patterned-satin-scarf.jpg",
    "MED-SCARF-003": "03-beige-knit-scarf.jpg",
    "MED-SCARF-004": "02-floral-scarf.jpg",
    "MED-SCARF-005": None,
    "MED-SCARF-006": "02-floral-scarf.jpg",
    "MED-SCARF-007": "03-gray-scarf.jpg",
    "MED-SCARF-008": "02-patterned-satin-scarf-02.jpg",

    # Bags
    "MED-BAG-001": "04-black-shoulder-bag.jpg",
    "MED-BAG-002": "05-cream-handbag.jpg",
    "MED-BAG-003": "06-brown-crossbody-bag.jpg",
    "MED-BAG-004": None,
    "MED-BAG-005": None,
    "MED-BAG-006": "05-cream-handbag-03.jpg",
    "MED-BAG-007": "05-black-chain-handbag.jpg",

    # Hats
    "MED-HAT-001": "07-burgundy-knit-beanie.jpg",
    "MED-HAT-002": "08-black-baseball-cap.jpg",
    "MED-HAT-003": None,
    "MED-HAT-004": None,

    # Clothing
    "MED-CLOTH-001": "08-cream-coat.jpg",
    "MED-CLOTH-002": "10-cream-womens-blouse.jpg",
    "MED-CLOTH-003": None,
    "MED-CLOTH-004": None,
    "MED-CLOTH-005": None,
    "MED-CLOTH-006": None,
    "MED-CLOTH-007": None,
    "MED-CLOTH-008": "09-beige-short-coat-02.jpg",
    "MED-CLOTH-009": None,
    "MED-CLOTH-010": None,
    "MED-CLOTH-011": None,
    "MED-CLOTH-012": None,

    # Jewelry
    "MED-ACC-001": "11-gold-pendant-necklace.jpg",
    "MED-ACC-002": "12-gold-delicate-bracelet.jpg",
    "MED-ACC-003": "13-gold-hoop-earrings.jpg",
    "MED-ACC-004": "12-pearl-earrings.jpg",
    "MED-ACC-005": None,
    "MED-ACC-006": "11-gold-necklace.jpg",
    "MED-ACC-007": None,
    "MED-ACC-008": "13-gold-bracelet.jpg",

    # Accessories
    "MED-STYLE-001": "14-sunglasses.jpg",
    "MED-STYLE-002": "15-black-belt.jpg",
    "MED-STYLE-003": "14-tortoiseshell-sunglasses.jpg",
    "MED-STYLE-004": "15-black-leather-belt.jpg",
    "MED-STYLE-005": None,
    "MED-STYLE-006": None,
    "MED-STYLE-007": None,
    "MED-STYLE-008": None,
    "MED-STYLE-009": None,
    "MED-STYLE-010": None,
    "MED-STYLE-011": None,
}

class Command(BaseCommand):
    help = "Seed 50 MEDISA demo products, images and opening stock."

    def add_arguments(self, parser):
        group = parser.add_mutually_exclusive_group()
        group.add_argument("--apply", action="store_true")
        group.add_argument("--dry-run", action="store_true")

    @property
    def assets_dir(self):
        return Path(settings.BASE_DIR) / "seed_assets" / "medisa_products"

    @staticmethod
    def _category_slug(name):
        return name.replace(" ", "-")

    def _manifest(self):
        image_dir = Path(settings.BASE_DIR) / "seed_assets" / "medisa_products"

        if not image_dir.exists():
            raise CommandError(
                f"Image directory does not exist: {image_dir}"
            )

        by_name = {
            path.name: path
            for path in image_dir.iterdir()
            if path.is_file()
        }

        product_skus = {
            row[2]
            for row in PRODUCT_ROWS
        }

        missing_keys = product_skus - IMAGE_BY_SKU.keys()
        extra_keys = IMAGE_BY_SKU.keys() - product_skus

        if missing_keys:
            raise CommandError(
                f"Missing IMAGE_BY_SKU entries: {sorted(missing_keys)}"
            )

        if extra_keys:
            raise CommandError(
                f"Unknown SKUs in IMAGE_BY_SKU: {sorted(extra_keys)}"
            )

        manifest = []

        for name, category_name, sku, price, quantity, description in PRODUCT_ROWS:
            image_name = IMAGE_BY_SKU[sku]

            image_path = None

            if image_name is not None:
                image_path = by_name.get(image_name)

                if image_path is None:
                    raise CommandError(
                        f"Image file for SKU {sku} does not exist: {image_name}"
                    )

            manifest.append({
                "name": name,
                "slug": sku.lower(),
                "category_name": category_name,
                "category_slug": self._category_slug(category_name),
                "sku": sku,
                "price": price,
                "quantity": quantity,
                "description": description,
                "image_path": image_path,
            })

        return manifest
    def handle(self, *args, **options):
        items = self._manifest()

        if len(items) != 50:
            raise CommandError(f"Expected 50 products, got {len(items)}.")

        skus = [item["sku"] for item in items]
        slugs = [item["slug"] for item in items]

        if len(skus) != len(set(skus)) or len(slugs) != len(set(slugs)):
            raise CommandError("Duplicate SKU or slug in product manifest.")

        if not options["apply"]:
            image_count = sum(
                1 for item in items if item["image_path"] is not None
            )

            self.stdout.write(self.style.WARNING(
                "DRY RUN: no database or media changes will be made."
            ))
            self.stdout.write(f"Products: {len(items)}")
            self.stdout.write(f"Products with images: {image_count}")
            self.stdout.write(f"Products without images: {len(items) - image_count}")
            self.stdout.write(f"Image directory: {self.assets_dir}")

            for item in items:
                image_name = (
                    item["image_path"].name
                    if item["image_path"] is not None
                    else "بدون تصویر"
                )

                self.stdout.write(
                    f"{item['name']} | {item['sku']} | "
                    f"{item['price']:,} تومان | {image_name}"
                )

            self.stdout.write("Use --apply after reviewing this plan.")
            return
        counts = {
            "created": 0,
            "reused": 0,
            "images": 0,
            "movements": 0,
        }
        stored_files = []

        try:
            with transaction.atomic():
                warehouse = self._get_warehouse()
                categories = self._get_categories(items)

                for item in items:
                    product, variant, created = self._get_or_create_product(
                        item,
                        categories[item["category_slug"]],
                    )

                    counts["created" if created else "reused"] += 1

                    if item["image_path"] is not None:
                        media, media_created = self._get_or_create_image(
                            product, item, stored_files
                        )
                        counts["images"] += int(media_created)

                        self._ensure_primary_registry(product, media)

                    legacy_v1_key = uuid.uuid5(
                        uuid.NAMESPACE_URL,
                        f"medisa-demo-products-v1:{item['sku']}:opening",
                    )
                    current_v2_key = uuid.uuid5(
                        uuid.NAMESPACE_URL,
                        f"medisa-demo-products-v2:{item['sku']}:opening",
                    )

                    if item["sku"] in LEGACY_OPENING_STOCK_SKUS:
                        idempotency_key = legacy_v1_key

                        if (
                            not StockMovement.objects.filter(
                                idempotency_key=legacy_v1_key
                            ).exists()
                            and StockMovement.objects.filter(
                                idempotency_key=current_v2_key
                            ).exists()
                        ):
                            idempotency_key = current_v2_key
                    else:
                        idempotency_key = current_v2_key

                    _, movement_created = record_stock_movement(
                        warehouse=warehouse,
                        product_variant=variant,
                        stock_condition=StockMovement.StockCondition.SELLABLE,
                        movement_type=StockMovement.MovementType.OPENING,
                        quantity_delta=item["quantity"],
                        idempotency_key=idempotency_key,
                        reason="موجودی اولیه محصولات نمونه مدیسا",
                        actor=None,
                    )
                    counts["movements"] += int(movement_created)

        except Exception as exc:
            for stored_name in stored_files:
                default_storage.delete(stored_name)

            raise CommandError(
                f"Seed failed; database transaction rolled back: {exc}"
            ) from exc

        self.stdout.write(self.style.SUCCESS("Seed completed successfully."))
        self.stdout.write(f"New products: {counts['created']}")
        self.stdout.write(f"Reused products: {counts['reused']}")
        self.stdout.write(f"New images: {counts['images']}")
        self.stdout.write(f"New stock movements: {counts['movements']}")
        self.stdout.write("Unrelated existing products were not modified.")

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

    def _get_categories(self, items):
        categories = {}
        unique_categories = {
            (item["category_slug"], item["category_name"])
            for item in items
        }

        for slug, name in sorted(unique_categories):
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
                    f"Category {slug} already exists with conflicting data."
                )

            categories[slug] = category

        return categories

    def _get_or_create_product(self, item, category):
        product_by_slug = Product.objects.filter(
            slug=item["slug"]
        ).first()

        variant = (
            ProductVariant.objects
            .filter(sku__iexact=item["sku"])
            .select_related("product")
            .first()
        )

        if variant is not None:
            product = variant.product

            if (
                product_by_slug is not None
                and product_by_slug.pk != product.pk
            ):
                raise CommandError(
                    f"Product/SKU conflict: {item['sku']}"
                )

        elif product_by_slug is not None:
            raise CommandError(
                f"Product exists without expected SKU: {item['sku']}"
            )

        else:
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

        product_matches = (
            product.name == item["name"]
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
                f"Existing product {item['sku']} differs from seed data. "
                "It will not be overwritten."
            )

        if not product.categories.filter(pk=category.pk).exists():
            raise CommandError(
                f"Product {item['sku']} is not linked to expected category."
            )

        return product, variant, False

    def _get_or_create_image(self, product, item, stored_files):
        filename = f"{item['sku'].lower()}-{item['image_path'].name}"

        media = ProductMedia.objects.filter(
            product=product,
            is_primary=True,
        ).first()

        if media:
            expected_names = {
                item["image_path"].name,
                filename,
            }
            legacy_name = LEGACY_PRIMARY_IMAGE_NAMES.get(item["sku"])

            if legacy_name:
                expected_names.add(legacy_name)

            existing_name = media.image.name.rsplit("/", 1)[-1]
            if existing_name not in expected_names:
                raise CommandError(
                    f"Unexpected primary image for {product.slug}: "
                    f"{existing_name}"
                )

            self._ensure_primary_registry(product, media)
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

        with item["image_path"].open("rb") as image_file:
            media.image.save(
                filename,
                File(image_file),
                save=False,
            )

        stored_files.append(media.image.name)
        media.save()

        return media, True

    @staticmethod
    def _ensure_primary_registry(product, media):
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
