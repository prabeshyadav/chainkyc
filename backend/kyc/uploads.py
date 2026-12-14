from django.conf import settings
from django.core.files import File

IMAGE_TYPES = ("image/jpeg", "image/png", "image/webp")
PDF_TYPE = "application/pdf"


def detect_content_type(head: bytes) -> str | None:
    """
    Identify a supported upload from its first bytes.
    """

    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    if head.startswith(b"%PDF-"):
        return PDF_TYPE
    return None


def read_content_type(file: File) -> str | None:
    file.seek(0)
    head = file.read(12)
    file.seek(0)
    return detect_content_type(head)


def validate_upload(file: File, *, label: str, allow_pdf: bool) -> None:
    """
    Reject uploads that are too large or not a supported image or PDF.
    """

    limit = settings.KYC_MAX_UPLOAD_BYTES
    if file.size > limit:
        raise ValueError(f"{label} must be {limit // (1024 * 1024)} MB or smaller.")

    allowed = (*IMAGE_TYPES, PDF_TYPE) if allow_pdf else IMAGE_TYPES
    if read_content_type(file) not in allowed:
        kinds = "a JPEG, PNG or WebP image, or a PDF" if allow_pdf else "a JPEG, PNG or WebP image"
        raise ValueError(f"{label} must be {kinds}.")
