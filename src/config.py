"""Shared constants for the AI Campus Lost & Found app."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "lostfound.db"
UPLOAD_DIR = DATA_DIR / "uploads"
THUMB_DIR = DATA_DIR / "thumbs"

MAX_IMAGE_MB = 5
MAX_IMAGE_BYTES = MAX_IMAGE_MB * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"jpg", "jpeg", "png", "webp"}

CATEGORIES = [
    "Wallet/Purse",
    "Mobile Phone",
    "Laptop/Tablet",
    "Keys",
    "Bag/Backpack",
    "Books/Notes",
    "Water Bottle",
    "Charger/Cables",
    "ID Card",
    "Clothing",
    "Watch/Jewellery",
    "Umbrella",
    "Headphones/Earbuds",
    "Other",
]

STATUSES = ("open", "pending_verification", "recovered", "rejected")
ITEM_TYPES = ("lost", "found")

ADMIN_PASSWORD_ENV = "LOSTFOUND_ADMIN_PASSWORD"
DEFAULT_MATCH_THRESHOLD = 0.30
EMBEDDING_DIM = 512
