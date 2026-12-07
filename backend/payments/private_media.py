import os
import uuid
from pathlib import Path, PurePosixPath

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivateFileSystemStorage(FileSystemStorage):
    """Private local storage with no public URL; staff access goes through a permissioned view."""

    def __init__(self):
        super().__init__(location=None, base_url=None)

    @property
    def base_location(self):
        return os.fspath(settings.PRIVATE_MEDIA_ROOT)

    @property
    def location(self):
        return self.base_location

    def url(self, name):
        raise ValueError("Private payment evidence has no public URL.")


private_receipt_storage = PrivateFileSystemStorage()


def private_receipt_upload_to(instance, filename):
    suffix = Path(PurePosixPath(filename).name).suffix.lower()
    if suffix not in {".jpg", ".jpeg", ".png", ".webp"}:
        suffix = ".img"
    return f"payments/receipts/{uuid.uuid4().hex}{suffix}"
