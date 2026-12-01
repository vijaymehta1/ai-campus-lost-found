"""Image handling with PIL only — uploads, thumbnails, demo placeholders."""
import colorsys
import hashlib
import io
import re
import uuid
from pathlib import Path
from typing import Union

from PIL import Image, ImageDraw, ImageFont

from .config import THUMB_DIR, UPLOAD_DIR

_SAFE_CHARS = re.compile(r"[^A-Za-z0-9._-]")


def _safe_filename(filename: str) -> str:
    base = Path(filename).name  # basename only — drops any directory part
    safe = _SAFE_CHARS.sub("", base).strip(".")
    return safe


def save_upload(data: bytes, filename: str,
                upload_dir: Union[str, Path] = UPLOAD_DIR) -> str:
    """Save uploaded bytes under upload_dir. Returns a relative path
    like 'uploads/<uuid>.jpg'. Rejects path traversal explicitly."""
    if ".." in filename or "/" in filename or "\\" in filename:
        # Only the basename is ever used; a traversal attempt is rejected
        # outright rather than silently sanitised.
        raise ValueError("Invalid filename: path traversal not allowed.")
    safe = _safe_filename(filename)
    if not safe or "." not in safe:
        raise ValueError("Invalid filename.")
    ext = safe.rsplit(".", 1)[-1].lower()
    unique = f"{uuid.uuid4().hex}.{ext}"
    dest_dir = Path(upload_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / unique
    dest.write_bytes(data)
    return f"uploads/{unique}"


def make_thumbnail(image_path: Union[str, Path],
                   thumb_dir: Union[str, Path] = THUMB_DIR,
                   size: tuple = (320, 320)) -> str:
    """Create a JPEG thumbnail. Returns a relative path like 'thumbs/<name>.jpg'."""
    src = Path(image_path)
    dest_dir = Path(thumb_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / (src.stem + "_thumb.jpg")
    with Image.open(src) as img:
        img = img.convert("RGB")
        img.thumbnail(size)
        img.save(dest, format="JPEG", quality=80)
    return f"thumbs/{dest.name}"


def _category_colour(category: str) -> tuple:
    digest = hashlib.md5(category.encode("utf-8")).hexdigest()
    hue = int(digest[:4], 16) / 65535.0
    r, g, b = colorsys.hls_to_rgb(hue, 0.45, 0.6)
    return (int(r * 255), int(g * 255), int(b * 255))


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list:
    words = text.split()
    lines, current = [], ""
    for word in words:
        trial = f"{current} {word}".strip()
        if draw.textlength(trial, font=font) <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def placeholder_image(title: str, category: str,
                      size: tuple = (640, 480)) -> Image.Image:
    """Deterministic demo placeholder: solid category colour, centred
    category label + title, plus a 'DEMO IMAGE' tag. Default PIL font only."""
    bg = _category_colour(category)
    img = Image.new("RGB", size, bg)
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default()
    w, h = size
    # "DEMO IMAGE" tag, top-left
    draw.text((16, 14), "DEMO IMAGE", fill=(255, 255, 255), font=font)
    # Category label, centred, upper-middle
    label = category.upper()
    label_w = draw.textlength(label, font=font)
    draw.text(((w - label_w) / 2, h * 0.30), label, fill=(255, 255, 255), font=font)
    # Title, wrapped and centred
    lines = _wrap_text(draw, title, font, w - 80)
    line_h = 18
    total_h = len(lines) * line_h
    y = (h - total_h) / 2 + 30
    for line in lines:
        lw = draw.textlength(line, font=font)
        draw.text(((w - lw) / 2, y), line, fill=(255, 255, 255), font=font)
        y += line_h
    return img


def image_to_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
