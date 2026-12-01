"""Pure validation helpers — no Streamlit imports."""
import io
import re
from datetime import date, datetime
from typing import Optional

from PIL import Image

from .config import ALLOWED_IMAGE_TYPES, CATEGORIES, MAX_IMAGE_BYTES


def validate_image_bytes(data: bytes, filename: str) -> tuple:
    """Return (ok, error). error is None when ok is True."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_IMAGE_TYPES:
        return False, f"Unsupported image type '.{ext}'. Allowed: {', '.join(sorted(ALLOWED_IMAGE_TYPES))}."
    if len(data) > MAX_IMAGE_BYTES:
        return False, f"Image is too large ({len(data) / (1024 * 1024):.1f} MB). Maximum is 5 MB."
    if len(data) == 0:
        return False, "Image file is empty."
    try:
        with Image.open(io.BytesIO(data)) as img:
            img.verify()
    except Exception:
        return False, "File is not a valid image."
    return True, None


def clean_text(s, max_len: int) -> str:
    if s is None:
        return ""
    return re.sub(r"\s+", " ", str(s)).strip()[:max_len]


def validate_report(fields: dict) -> list:
    errors = []
    title = (fields.get("title") or "").strip()
    if len(title) < 3 or len(title) > 100:
        errors.append("Title must be 3–100 characters long.")
    if fields.get("category") not in CATEGORIES:
        errors.append("Category is not valid.")
    description = fields.get("description") or ""
    if len(description) > 1000:
        errors.append("Description must be at most 1000 characters.")
    location = (fields.get("location") or "").strip()
    if len(location) < 2 or len(location) > 120:
        errors.append("Location must be 2–120 characters long.")
    date_seen = (fields.get("date_seen") or "").strip()
    if date_seen:
        try:
            parsed = datetime.strptime(date_seen, "%Y-%m-%d").date()
            if parsed > date.today():
                errors.append("Date cannot be in the future.")
        except ValueError:
            errors.append("Date must be a valid date in YYYY-MM-DD format.")
    else:
        errors.append("Date is required.")
    time_seen = (fields.get("time_seen") or "").strip()
    if time_seen:
        try:
            datetime.strptime(time_seen, "%H:%M")
        except ValueError:
            errors.append("Time must be in HH:MM format (or left blank).")
    contact = fields.get("contact") or ""
    if len(contact) > 120:
        errors.append("Contact must be at most 120 characters.")
    elif contact and ("<" in contact or ">" in contact):
        errors.append("Contact must not contain '<' or '>'.")
    if fields.get("type") not in ("lost", "found"):
        errors.append("Type must be 'lost' or 'found'.")
    return errors


def mask_contact(contact: str) -> str:
    if not contact:
        return ""
    return contact[:2] + "***"
