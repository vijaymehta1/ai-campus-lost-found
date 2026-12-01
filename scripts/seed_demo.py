#!/usr/bin/env python3
"""Seed the demo database: python scripts/seed_demo.py [--reset] [--db PATH]

Runs from the repo root or from anywhere (repo root is added to sys.path).
"""
import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.config import DB_PATH, UPLOAD_DIR  # noqa: E402
from src.seed import reset_demo, seed_demo  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed demo lost & found items.")
    parser.add_argument("--reset", action="store_true",
                        help="Delete all items and seed files first.")
    parser.add_argument("--db", default=str(DB_PATH),
                        help="Path to the SQLite database.")
    args = parser.parse_args()

    db_path = Path(args.db)
    upload_dir = UPLOAD_DIR if db_path == DB_PATH else db_path.parent / "uploads"

    if args.reset:
        result = reset_demo(db_path, upload_dir)
        print(f"Reset: deleted {result['items_deleted']} items, "
              f"{result['files_deleted']} seed image files.")

    count = seed_demo(db_path, upload_dir, force=args.reset)
    if count == 0:
        print("Database already has items — nothing seeded. Use --reset to reseed.")
    else:
        print(f"Seeded {count} demo items into {db_path}.")


if __name__ == "__main__":
    main()
