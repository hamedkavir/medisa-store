from pathlib import Path

from django.core.exceptions import ValidationError
from django.db.models.fields.files import FieldFile
from django.utils.translation import gettext_lazy as _
from PIL import Image, UnidentifiedImageError


MAX_IMAGE_BYTES = 20 * 1024 * 1024
MAX_IMAGE_SIDE = 10000
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def validate_catalog_image(image):
    if image.size > MAX_IMAGE_BYTES:
        raise ValidationError(_("حجم تصویر نباید بیشتر از ۲۰ مگابایت باشد."))
    if Path(image.name).suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(_("قالب تصویر باید JPEG، PNG یا WebP باشد."))

    # A storage-backed FieldFile opens its underlying file lazily when Pillow
    # reads it. Close only a handle opened by this validator; preserve a handle
    # that the caller already had open. UploadedFile objects remain open for
    # the subsequent storage save.
    is_field_file = isinstance(image, FieldFile)
    was_open = is_field_file and image._file is not None

    try:
        image.seek(0)
        with Image.open(image) as decoded:
            width, height = decoded.size
            decoded.verify()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValidationError(_("فایل تصویر معتبر نیست.")) from exc
    finally:
        if is_field_file and not was_open:
            if image._file is not None:
                image.close()
        else:
            image.seek(0)

    if width > MAX_IMAGE_SIDE or height > MAX_IMAGE_SIDE:
        raise ValidationError(_("ابعاد تصویر بیش از حد مجاز است."))
