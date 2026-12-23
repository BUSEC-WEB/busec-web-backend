import io

import pytest
from PIL import Image

from shared.image_resizer import resize_image


def make_image(width: int, height: int, fmt: str = "JPEG") -> io.BytesIO:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color="blue").save(buf, format=fmt)
    buf.seek(0)
    return buf


def test_resizes_wide_image_to_1600px_width():
    result = resize_image(make_image(3200, 1600))
    with Image.open(io.BytesIO(result)) as img:
        assert img.width == 1600
        assert img.height == 800


def test_keeps_smaller_image_width():
    result = resize_image(make_image(800, 600))
    with Image.open(io.BytesIO(result)) as img:
        assert img.size == (800, 600)


def test_rejects_non_image():
    with pytest.raises(ValueError):
        resize_image(io.BytesIO(b"not an image"))


@pytest.mark.parametrize("fmt", ["JPEG", "WEBP"])
def test_jpeg_and_webp_use_quality_80(fmt, monkeypatch):
    source = make_image(800, 600, fmt)
    original_save = Image.Image.save
    save_options = []

    def track_save(image, fp, format=None, **params):
        save_options.append((format, params))
        return original_save(image, fp, format=format, **params)

    monkeypatch.setattr(Image.Image, "save", track_save)

    result = resize_image(source)

    assert save_options == [(fmt, {"quality": 80})]
    with Image.open(io.BytesIO(result)) as img:
        assert img.format == fmt


def test_png_preserves_transparency_with_lossless_optimization(monkeypatch):
    source = io.BytesIO()
    original = Image.new("RGBA", (20, 20), color=(0, 0, 255, 0))
    original.putpixel((10, 10), (0, 0, 255, 255))
    original.save(source, format="PNG")
    source.seek(0)

    original_save = Image.Image.save
    save_options = []

    def track_save(image, fp, format=None, **params):
        save_options.append((format, params))
        return original_save(image, fp, format=format, **params)

    monkeypatch.setattr(Image.Image, "save", track_save)

    result = resize_image(source)

    assert save_options == [("PNG", {"optimize": True})]
    with Image.open(io.BytesIO(result)) as img:
        assert img.format == "PNG"
        assert img.mode == "RGBA"
        assert list(img.get_flattened_data()) == list(original.get_flattened_data())


def test_rejects_file_over_max_image_upload_bytes(settings):
    settings.MAX_IMAGE_UPLOAD_BYTES = 100
    oversized = make_image(1200, 900)

    with pytest.raises(ValueError):
        resize_image(oversized)


def test_rejects_oversize_before_opening_image(settings, monkeypatch):
    settings.MAX_IMAGE_UPLOAD_BYTES = 100

    def boom(*a, **kw):
        raise AssertionError("Image.open should not be called")

    monkeypatch.setattr("shared.image_resizer.Image.open", boom)
    with pytest.raises(ValueError, match="maximum allowed size"):
        resize_image(make_image(1200, 900))


def test_other_formats_use_pillow_defaults(monkeypatch):
    source = make_image(800, 600, "GIF")
    original_save = Image.Image.save
    save_options = []

    def track_save(image, fp, format=None, **params):
        save_options.append((format, params))
        return original_save(image, fp, format=format, **params)

    monkeypatch.setattr(Image.Image, "save", track_save)

    result = resize_image(source)

    assert save_options == [("GIF", {})]
    with Image.open(io.BytesIO(result)) as img:
        assert img.format == "GIF"
