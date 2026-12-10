from __future__ import annotations

from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from catalog.models import ProductMedia, ProductVariant


# Each pair contains the two supplementary gallery images for one product SKU.
GALLERY_IMAGES = {
    "MED-SCARF-001": (
        "01-pink-cotton-scarf-02.jpg",
        "01-pink-cotton-scarf-03.jpg",
    ),
    "MED-SCARF-002": (
        "02-patterned-satin-scarf-02.jpg",
        "02-patterned-satin-scarf-03.jpg",
    ),
    "MED-SCARF-003": (
        "03-beige-knit-scarf-02.jpg",
        "03-beige-knit-scarf-03.jpg",
    ),
    "MED-BAG-001": (
        "04-black-shoulder-bag-02.jpg",
        "04-black-shoulder-bag-03.jpg",
    ),
    "MED-BAG-002": (
        "05-cream-handbag-02.jpg",
        "05-cream-handbag-03.jpg",
    ),
    "MED-BAG-003": (
        "06-brown-crossbody-bag-02.jpg",
        "06-brown-crossbody-bag-03.jpg",
    ),
    "MED-HAT-001": (
        "07-burgundy-knit-beanie-02.jpg",
        "07-burgundy-knit-beanie-03.jpg",
    ),
    "MED-HAT-002": (
        "08-black-baseball-cap-02.jpg",
        "08-black-baseball-cap-03.jpg",
    ),
    "MED-CLOTH-001": (
        "09-beige-short-coat-02.jpg",
        "09-beige-short-coat-03.jpg",
    ),
    "MED-CLOTH-002": (
        "10-cream-womens-blouse-02.jpg",
        "10-cream-womens-blouse-03.jpg",
    ),
    "MED-ACC-001": (
        "11-gold-pendant-necklace-02.jpg",
        "11-gold-pendant-necklace-03.jpg",
    ),
    "MED-ACC-002": (
        "12-gold-delicate-bracelet-02.jpg",
        "12-gold-delicate-bracelet-03.jpg",
    ),
    "MED-ACC-003": (
        "13-gold-hoop-earrings-02.jpg",
        "13-gold-hoop-earrings-03.jpg",
    ),
    "MED-STYLE-001": (
        "14-tortoiseshell-sunglasses-02.jpg",
        "14-tortoiseshell-sunglasses-03.jpg",
    ),
    "MED-STYLE-002": (
        "15-black-leather-belt-02.jpg",
        "15-black-leather-belt-03.jpg",
    ),
}


class Command(BaseCommand):
    help = (
        "Add the approved supplementary MEDISA demo product gallery images. "
        "The command is a dry run unless --apply is supplied."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Save missing gallery images to the database and media storage.",
        )

    @property
    def assets_dir(self) -> Path:
        return (
            Path(settings.BASE_DIR)
            / "seed_assets"
            / "medisa_products"
        )

    def handle(self, *args, **options):
        products = self._resolve_products()
        self._validate_files()

        plan = []
        errors = []

        for sku, filenames in GALLERY_IMAGES.items():
            product = products[sku]
            existing_media = list(
                ProductMedia.objects.filter(product=product).only(
                    "id", "image", "is_primary", "position"
                )
            )
            by_filename = {
                Path(media.image.name).name: media
                for media in existing_media
                if media.image
            }

            for filename in filenames:
                existing = by_filename.get(filename)
                if existing is not None:
                    if existing.is_primary:
                        errors.append(
                            f"{sku}: {filename} is already marked primary."
                        )
                    else:
                        plan.append((sku, product, filename, "skip"))
                else:
                    plan.append((sku, product, filename, "add"))

        if errors:
            raise CommandError("\n".join(errors))

        additions = [item for item in plan if item[3] == "add"]
        skipped = [item for item in plan if item[3] == "skip"]

        self.stdout.write(f"Products checked: {len(products)}")
        self.stdout.write(f"Gallery files checked: {sum(map(len, GALLERY_IMAGES.values()))}")
        self.stdout.write(f"New images to add: {len(additions)}")
        self.stdout.write(f"Already registered (will skip): {len(skipped)}")

        for sku, _product, filename, action in plan:
            label = "ADD " if action == "add" else "SKIP"
            self.stdout.write(f"  {label} | {sku} | {filename}")

        if not options["apply"]:
            self.stdout.write(
                self.style.WARNING(
                    "DRY RUN: no database or media files were changed. "
                    "Run again with --apply to register the missing images."
                )
            )
            return

        stored_files = []
        created_count = 0

        try:
            with transaction.atomic():
                for sku, product, filename, action in plan:
                    if action == "skip":
                        continue

                    image_path = self.assets_dir / filename
                    current_max_position = (
                        ProductMedia.objects.filter(product=product)
                        .order_by("-position")
                        .values_list("position", flat=True)
                        .first()
                    )
                    next_position = (
                        0 if current_max_position is None
                        else current_max_position + 1
                    )

                    media = ProductMedia(
                        product=product,
                        alt_text=f"{product.name} - تصویر تکمیلی",
                        position=next_position,
                        is_primary=False,
                    )

                    with image_path.open("rb") as image_file:
                        media.image.save(
                            filename,
                            File(image_file),
                            save=False,
                        )

                    stored_files.append(media.image.name)
                    media.save()
                    created_count += 1

        except Exception as exc:
            # Storage writes are not rolled back by the database transaction.
            for stored_name in stored_files:
                default_storage.delete(stored_name)

            raise CommandError(
                f"Gallery import failed; database transaction was rolled back: {exc}"
            ) from exc

        self.stdout.write(
            self.style.SUCCESS(
                f"Gallery import completed. New images registered: {created_count}. "
                f"Existing images skipped: {len(skipped)}."
            )
        )
        self.stdout.write(
            "Primary images and ProductPrimaryMedia registry were not modified."
        )

    def _resolve_products(self):
        products = {}

        for sku in GALLERY_IMAGES:
            matches = list(
                ProductVariant.objects.filter(sku__iexact=sku)
                .select_related("product")[:2]
            )
            if len(matches) != 1:
                raise CommandError(
                    f"Expected exactly one product variant for SKU {sku}; "
                    f"found {len(matches)}."
                )
            products[sku] = matches[0].product

        product_ids = [product.pk for product in products.values()]
        if len(product_ids) != len(set(product_ids)):
            raise CommandError(
                "Two or more gallery SKUs resolve to the same product."
            )

        return products

    def _validate_files(self):
        expected = [
            filename
            for filenames in GALLERY_IMAGES.values()
            for filename in filenames
        ]
        if len(expected) != 30 or len(set(expected)) != 30:
            raise CommandError(
                "Gallery manifest must contain exactly 30 unique filenames."
            )

        missing = [
            filename
            for filename in expected
            if not (self.assets_dir / filename).is_file()
        ]
        if missing:
            raise CommandError(
                f"Missing gallery files in {self.assets_dir}: "
                + ", ".join(missing)
            )
