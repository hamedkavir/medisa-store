from pathlib import Path

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _


MAX_IMAGE_BYTES = 20 * 1024 * 1024
MAX_IMAGE_SIDE = 10000
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def validate_catalog_image(image):
    if image.size > MAX_IMAGE_BYTES:
        raise ValidationError(_("حجم تصویر نباید بیشتر از ۲۰ مگابایت باشد."))
    if Path(image.name).suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(_("قالب تصویر باید JPEG، PNG یا WebP باشد."))
    if image.width > MAX_IMAGE_SIDE or image.height > MAX_IMAGE_SIDE:
        raise ValidationError(_("ابعاد تصویر بیش از حد مجاز است."))
