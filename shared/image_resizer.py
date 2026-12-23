import io
from typing import IO

from django.conf import settings
from PIL import Image, UnidentifiedImageError


def resize_image(
    file_obj: IO[bytes],
    max_width: int = 1600,
    quality: int = 80,
) -> bytes:
    """
    Output format policy:
    - JPEG, WebP: format preserved, encoded at quality (default 80).
    - PNG: format and transparency preserved, lossless optimize=True
      (PNG has no lossy quality setting, so quality is ignored).
    - Any other format Pillow accepts: format preserved, saved with
      Pillow's default options.
    """
    if max_width <= 0:
        raise ValueError("max_width must be greater than zero.")
    if not 0 <= quality <= 100:
        raise ValueError("quality must be between 0 and 100.")

    max_bytes = getattr(settings, "MAX_IMAGE_UPLOAD_BYTES", None)
    file_obj.seek(0)
    raw = file_obj.read(max_bytes + 1) if max_bytes is not None else file_obj.read()

    if max_bytes is not None and len(raw) > max_bytes:
        raise ValueError("Uploaded file exceeds maximum allowed size.")

    try:
        with Image.open(io.BytesIO(raw)) as check:
            check.verify()
        with Image.open(io.BytesIO(raw)) as img:
            fmt = img.format
            img.thumbnail((max_width, 10_000_000), Image.Resampling.LANCZOS)

            output = io.BytesIO()
            if fmt in ("JPEG", "WEBP"):
                img.save(output, format=fmt, quality=quality)
            elif fmt == "PNG":
                img.save(output, format=fmt, optimize=True)
            else:
                img.save(output, format=fmt)
            return output.getvalue()
    except (
        UnidentifiedImageError,
        OSError,
        TypeError,
        ValueError,
        Image.DecompressionBombError,
    ) as exc:
        raise ValueError("Uploaded file is not a valid image.") from exc
