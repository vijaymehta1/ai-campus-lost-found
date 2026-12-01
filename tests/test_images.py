"""Tests for src/images.py — uploads, thumbnails, placeholders."""
import io
from pathlib import Path

import pytest
from PIL import Image

from src.images import (
    image_to_bytes,
    make_thumbnail,
    placeholder_image,
    save_upload,
)


def _png_bytes(size=(400, 300), colour=(200, 30, 30)):
    buf = io.BytesIO()
    Image.new("RGB", size, colour).save(buf, format="PNG")
    return buf.getvalue()


def test_save_upload_rejects_path_traversal(tmp_path):
    data = _png_bytes()
    for bad_name in ("../evil.png", "../../etc/evil.png", "sub/evil.png",
                     "evil\\..\\win.png", "..\\evil.png"):
        with pytest.raises(ValueError, match="path traversal"):
            save_upload(data, bad_name, upload_dir=tmp_path / "uploads")


def test_save_upload_happy_path(tmp_path):
    upload_dir = tmp_path / "uploads"
    rel = save_upload(_png_bytes(), "photo.png", upload_dir=upload_dir)
    assert rel.startswith("uploads/")
    assert rel.endswith(".png")
    saved = upload_dir / Path(rel).name
    assert saved.exists()
    assert saved.read_bytes() == _png_bytes()


def test_save_upload_rejects_bad_filename(tmp_path):
    with pytest.raises(ValueError):
        save_upload(_png_bytes(), "noextension", upload_dir=tmp_path / "u")


def test_thumbnail_creation_returns_real_jpeg(tmp_path):
    src = tmp_path / "source.png"
    src.write_bytes(_png_bytes(size=(800, 600)))
    thumb_dir = tmp_path / "thumbs"
    rel = make_thumbnail(src, thumb_dir=thumb_dir, size=(320, 320))
    assert rel == "thumbs/source_thumb.jpg"
    thumb = thumb_dir / "source_thumb.jpg"
    assert thumb.exists()
    with Image.open(thumb) as img:
        assert img.format == "JPEG"
        assert img.size[0] <= 320 and img.size[1] <= 320
        assert img.size == (320, 240)  # aspect preserved


def test_placeholder_image_size_and_determinism():
    img1 = placeholder_image("Black leather wallet", "Wallet/Purse", (640, 480))
    img2 = placeholder_image("Black leather wallet", "Wallet/Purse", (640, 480))
    assert isinstance(img1, Image.Image)
    assert img1.size == (640, 480)
    assert img1.mode == "RGB"
    # deterministic: same inputs -> identical pixels
    assert img1.tobytes() == img2.tobytes()

    small = placeholder_image("Keys", "Keys", (200, 150))
    assert small.size == (200, 150)


def test_placeholder_image_colour_varies_by_category():
    wallet = placeholder_image("Wallet", "Wallet/Purse", (100, 80))
    keys = placeholder_image("Keys", "Keys", (100, 80))
    bottle = placeholder_image("Bottle", "Water Bottle", (100, 80))
    assert wallet.getpixel((0, 0)) != keys.getpixel((0, 0))
    assert keys.getpixel((0, 0)) != bottle.getpixel((0, 0))
    # same category -> same background colour regardless of title
    assert wallet.getpixel((0, 0)) == placeholder_image(
        "Something else", "Wallet/Purse", (100, 80)).getpixel((0, 0))


def test_image_to_bytes_round_trip():
    img = placeholder_image("Test", "Keys", (120, 90))
    data = image_to_bytes(img)
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    with Image.open(io.BytesIO(data)) as restored:
        assert restored.size == (120, 90)
