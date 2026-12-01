"""Fictional demo seed data ONLY — clearly labelled demo items.

All names/locations are fictional; no real people. Demo items have
no contact details. Dates are computed relative to today so the
seed data always looks recent.
"""
from datetime import date, timedelta
from pathlib import Path
from typing import Union

from .config import DB_PATH, UPLOAD_DIR
from .db import add_item, get_conn, init_db
from .images import image_to_bytes, placeholder_image


def _days_ago(n: int) -> str:
    return (date.today() - timedelta(days=n)).isoformat()


SEED_ITEMS = [
    {"type": "lost", "title": "Black leather wallet", "category": "Wallet/Purse",
     "description": "Black leather wallet with a few cash notes and a bus pass inside.",
     "location": "Library", "days_ago": 1, "time_seen": "15:30"},
    {"type": "found", "title": "Blue water bottle", "category": "Water Bottle",
     "description": "Blue steel water bottle found on a bench near the treadmill area.",
     "location": "Gym", "days_ago": 2, "time_seen": "08:15"},
    {"type": "lost", "title": "iPhone 13 — black", "category": "Mobile Phone",
     "description": "Black iPhone 13 in a clear case, last seen on a canteen table.",
     "location": "Canteen", "days_ago": 3, "time_seen": "13:00"},
    {"type": "found", "title": "Set of keys with red keychain", "category": "Keys",
     "description": "Bunch of 4 keys with a red keychain, found on the footpath.",
     "location": "Hostel Block B", "days_ago": 4, "time_seen": "18:45"},
    {"type": "lost", "title": "Red backpack", "category": "Bag/Backpack",
     "description": "Red backpack with notebooks and a pencil pouch inside.",
     "location": "Lecture Hall 2", "days_ago": 5, "time_seen": "11:20"},
    {"type": "found", "title": "Black umbrella", "category": "Umbrella",
     "description": "Plain black folding umbrella left near the entrance.",
     "location": "Main Gate", "days_ago": 6, "time_seen": "09:00"},
    {"type": "lost", "title": "Spectacles in brown case", "category": "Other",
     "description": "Black-frame spectacles in a brown hard case.",
     "location": "Lab 3", "days_ago": 7, "time_seen": "14:10"},
    {"type": "found", "title": "Silver wrist watch", "category": "Watch/Jewellery",
     "description": "Silver analogue wrist watch with a metal strap.",
     "location": "Sports Complex", "days_ago": 8, "time_seen": "17:30"},
    {"type": "lost", "title": "Chemistry textbook", "category": "Books/Notes",
     "description": "Second-year chemistry textbook with handwritten notes in the margins.",
     "location": "Library", "days_ago": 9, "time_seen": "10:05"},
    {"type": "found", "title": "Wired earphones — white", "category": "Headphones/Earbuds",
     "description": "White wired earphones found under a seat in the front row.",
     "location": "Auditorium", "days_ago": 10, "time_seen": "12:40"},
    {"type": "lost", "title": "Grey hoodie", "category": "Clothing",
     "description": "Plain grey hoodie, size M, left on the sidelines.",
     "location": "Football Ground", "days_ago": 12, "time_seen": "16:00"},
    {"type": "found", "title": "Student ID card", "category": "ID Card",
     "description": "Student ID card in a transparent holder, photo side down.",
     "location": "Admin Block", "days_ago": 13, "time_seen": "09:50"},
]


def _item_dict(seed: dict) -> dict:
    return {
        "type": seed["type"],
        "title": seed["title"],
        "category": seed["category"],
        "description": seed["description"],
        "location": seed["location"],
        "date_seen": _days_ago(seed["days_ago"]),
        "time_seen": seed["time_seen"],
        "contact": "",
        "status": "open",
    }


def seed_demo(db_path: Union[str, Path] = DB_PATH,
              upload_dir: Union[str, Path] = UPLOAD_DIR,
              force: bool = False) -> int:
    """Insert the 12 demo items (with a placeholder image each).
    Returns the number inserted; returns 0 if the table already has
    rows and force is False."""
    init_db(db_path)
    conn = get_conn(db_path)
    try:
        existing = conn.execute("SELECT COUNT(*) AS n FROM items").fetchone()["n"]
    finally:
        conn.close()
    if existing > 0 and not force:
        return 0
    upload_dir = Path(upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    count = 0
    for i, seed in enumerate(SEED_ITEMS, start=1):
        item_id = add_item(db_path, **_item_dict(seed))
        img = placeholder_image(seed["title"], seed["category"])
        filename = upload_dir / f"seed-{i}.png"
        filename.write_bytes(image_to_bytes(img))
        conn = get_conn(db_path)
        try:
            conn.execute("UPDATE items SET image_path = ? WHERE id = ?",
                         (f"uploads/seed-{i}.png", item_id))
            conn.commit()
        finally:
            conn.close()
        count += 1
    return count


def reset_demo(db_path: Union[str, Path] = DB_PATH,
               upload_dir: Union[str, Path] = UPLOAD_DIR) -> dict:
    """Delete all items and the seed upload files. Returns counts."""
    init_db(db_path)
    conn = get_conn(db_path)
    try:
        cur = conn.execute("DELETE FROM items")
        items_deleted = cur.rowcount
        conn.commit()
    finally:
        conn.close()
    files_deleted = 0
    upload_dir = Path(upload_dir)
    if upload_dir.exists():
        for f in upload_dir.glob("seed-*.png"):
            f.unlink()
            files_deleted += 1
    return {"items_deleted": items_deleted, "files_deleted": files_deleted}
