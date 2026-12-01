"""Tests for src/validation.py — report/image validation and helpers."""
import io
from datetime import date, timedelta

import pytest
from PIL import Image

from src.config import MAX_IMAGE_BYTES
from src.validation import (
    clean_text,
    mask_contact,
    validate_image_bytes,
    validate_report,
)


def _png_bytes(size=(100, 100), colour=(10, 20, 30)):
    buf = io.BytesIO()
    Image.new("RGB", size, colour).save(buf, format="PNG")
    return buf.getvalue()


GOOD_REPORT = {
    "type": "lost",
    "title": "Black leather wallet",
    "category": "Wallet/Purse",
    "description": "Black leather wallet with a few cash notes inside.",
    "location": "Library",
    "date_seen": date.today().isoformat(),
    "time_seen": "15:30",
    "contact": "9876543210",
}


def test_validate_report_good_report_zero_errors():
    assert validate_report(dict(GOOD_REPORT)) == []


def test_validate_report_bad_report_gives_errors():
    bad = dict(GOOD_REPORT)
    bad["title"] = "ab"  # too short
    bad["category"] = "Spaceship"  # not a valid category
    bad["date_seen"] = (date.today() + timedelta(days=1)).isoformat()  # future
    bad["time_seen"] = "25:99"  # invalid time
    bad["contact"] = "<script>alert(1)</script>"  # HTML in contact
    errors = validate_report(bad)
    assert len(errors) == 5
    assert any("Title" in e for e in errors)
    assert any("Category" in e for e in errors)
    assert any("future" in e for e in errors)
    assert any("Time" in e for e in errors)
    assert any("Contact" in e for e in errors)


def test_validate_report_each_field():
    fields = dict(GOOD_REPORT, title="x" * 101)
    assert any("Title" in e for e in validate_report(fields))
    fields = dict(GOOD_REPORT, location="L")
    assert any("Location" in e for e in validate_report(fields))
    fields = dict(GOOD_REPORT, date_seen="")
    assert any("Date is required" in e for e in validate_report(fields))
    fields = dict(GOOD_REPORT, date_seen="2026-13-40")
    assert any("Date" in e for e in validate_report(fields))
    fields = dict(GOOD_REPORT, date_seen="28-11-2026")
    assert any("Date" in e for e in validate_report(fields))
    fields = dict(GOOD_REPORT, description="x" * 1001)
    assert any("Description" in e for e in validate_report(fields))
    fields = dict(GOOD_REPORT, contact="x" * 121)
    assert any("Contact" in e for e in validate_report(fields))
    fields = dict(GOOD_REPORT, type="stolen")
    assert any("Type" in e for e in validate_report(fields))
    # blank time is allowed
    fields = dict(GOOD_REPORT, time_seen="")
    assert validate_report(fields) == []


def test_validate_image_bytes_valid_png():
    ok, err = validate_image_bytes(_png_bytes(), "photo.png")
    assert ok is True
    assert err is None


def test_validate_image_bytes_oversized_fails():
    big = b"x" * (MAX_IMAGE_BYTES + 1)
    ok, err = validate_image_bytes(big, "photo.png")
    assert ok is False
    assert "too large" in err
    assert "5 MB" in err


def test_validate_image_bytes_non_image_fails():
    ok, err = validate_image_bytes(b"this is not an image at all", "photo.png")
    assert ok is False
    assert "not a valid image" in err


def test_validate_image_bytes_empty_fails():
    ok, err = validate_image_bytes(b"", "photo.png")
    assert ok is False
    assert "empty" in err


def test_validate_image_bytes_bad_extension_fails():
    ok, err = validate_image_bytes(_png_bytes(), "photo.gif")
    assert ok is False
    assert "Unsupported image type" in err
    ok, err = validate_image_bytes(_png_bytes(), "photo")
    assert ok is False
    ok, err = validate_image_bytes(_png_bytes(), "photo.bmp")
    assert ok is False


@pytest.mark.parametrize("contact,expected", [
    ("9876543210", "98***"),
    ("ab", "ab***"),
    ("", ""),
    (None, ""),
])
def test_mask_contact(contact, expected):
    assert mask_contact(contact) == expected


def test_clean_text_collapses_whitespace_and_truncates():
    assert clean_text("  Black   leather\n\t wallet  ", 100) == "Black leather wallet"
    assert clean_text("x" * 200, 10) == "x" * 10
    assert clean_text(None, 100) == ""
    assert clean_text("", 100) == ""
    assert clean_text("  hello world  ", 100) == "hello world"
