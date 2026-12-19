import io

from django.conf import settings
from PIL import Image, UnidentifiedImageError


def resize_image(file_obj, max_width: int = 1600, quality: int = 80) -> bytes:
    max_bytes = getattr(settings, "MAX_IMAGE_UPLOAD_BYTES", None)
    if hasattr(file_obj, "read"):
        size = getattr(file_obj, "size", None)
        if max_bytes is not None and size is not None and size > max_bytes:
            raise ValueError("Uploaded file exceeds maximum allowed size.")
        raw = file_obj.read(max_bytes + 1) if max_bytes is not None else file_obj.read()
    else:
        raw = file_obj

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
