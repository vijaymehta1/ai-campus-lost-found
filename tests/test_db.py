"""Tests for src/db.py — SQLite storage layer."""
import sqlite3

import numpy as np
import pytest

from src.db import (
    add_item,
    count_by_status,
    delete_item,
    get_embedding,
    get_item,
    init_db,
    list_items,
    set_embedding,
    update_item_status,
)

BASE_FIELDS = {
    "type": "lost",
    "title": "Black leather wallet",
    "category": "Wallet/Purse",
    "description": "Black leather wallet with cash and a bus pass.",
    "location": "Library",
    "date_seen": "2026-11-28",
    "time_seen": "15:30",
    "contact": "9876543210",
    "status": "open",
}


def _add(db, **overrides):
    fields = dict(BASE_FIELDS)
    fields.update(overrides)
    return add_item(db, **fields)


def test_init_creates_table_and_indexes(tmp_path):
    db = tmp_path / "test.db"
    init_db(db)
    conn = sqlite3.connect(str(db))
    try:
        tables = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        assert "items" in tables
        indexes = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index'")}
        assert "idx_items_type_status" in indexes
        assert "idx_items_category" in indexes
        assert "idx_items_date_seen" in indexes
        cols = {r[1] for r in conn.execute("PRAGMA table_info(items)")}
        for expected in ("id", "type", "title", "category", "description",
                         "location", "date_seen", "time_seen", "contact",
                         "status", "image_path", "embedding", "claim_note",
                         "created_at", "updated_at"):
            assert expected in cols
    finally:
        conn.close()
    # init is idempotent
    init_db(db)


def test_add_get_round_trip(tmp_db):
    item_id = _add(tmp_db)
    item = get_item(item_id, tmp_db)
    assert item is not None
    assert item["id"] == item_id
    assert item["title"] == "Black leather wallet"
    assert item["type"] == "lost"
    assert item["category"] == "Wallet/Purse"
    assert item["location"] == "Library"
    assert item["date_seen"] == "2026-11-28"
    assert item["contact"] == "9876543210"
    assert item["status"] == "open"
    assert item["created_at"]
    assert get_item(999999, tmp_db) is None


def test_list_items_filters(tmp_db):
    _add(tmp_db, title="Black leather wallet", type="lost",
         category="Wallet/Purse", location="Library",
         description="Black leather wallet with cash and a bus pass.",
         date_seen="2026-11-20", status="open")
    _add(tmp_db, title="Blue water bottle", type="found",
         category="Water Bottle", location="Gym",
         description="Blue steel bottle found on a bench.",
         date_seen="2026-11-25", status="open")
    _add(tmp_db, title="Red backpack", type="lost",
         category="Bag/Backpack", location="Lecture Hall 2",
         description="Red backpack with notebooks inside.",
         date_seen="2026-11-28", status="recovered")
    _add(tmp_db, title="Library book — chemistry", type="found",
         category="Books/Notes", location="Library Reading Room",
         description="Second-year chemistry textbook.",
         date_seen="2026-11-22", status="open")

    assert len(list_items(db_path=tmp_db)) == 4

    assert {i["title"] for i in list_items(type="lost", db_path=tmp_db)} == {
        "Black leather wallet", "Red backpack"}
    assert {i["title"] for i in list_items(type="found", db_path=tmp_db)} == {
        "Blue water bottle", "Library book — chemistry"}

    assert [i["title"] for i in list_items(status="recovered", db_path=tmp_db)] == [
        "Red backpack"]
    assert len(list_items(status="open", db_path=tmp_db)) == 3

    assert [i["title"] for i in list_items(category="Water Bottle", db_path=tmp_db)] == [
        "Blue water bottle"]

    # location substring, case-insensitive
    assert {i["title"] for i in list_items(location_like="libr", db_path=tmp_db)} == {
        "Black leather wallet", "Library book — chemistry"}
    assert [i["title"] for i in list_items(location_like="GYM", db_path=tmp_db)] == [
        "Blue water bottle"]

    # date range (inclusive)
    assert {i["title"] for i in list_items(
        date_from="2026-11-22", date_to="2026-11-25", db_path=tmp_db)} == {
        "Blue water bottle", "Library book — chemistry"}
    assert [i["title"] for i in list_items(date_from="2026-11-28", db_path=tmp_db)] == [
        "Red backpack"]

    # free-text search across title / description / location
    assert [i["title"] for i in list_items(search="wallet", db_path=tmp_db)] == [
        "Black leather wallet"]
    assert [i["title"] for i in list_items(search="WALLET", db_path=tmp_db)] == [
        "Black leather wallet"]
    assert [i["title"] for i in list_items(search="bus pass", db_path=tmp_db)] == [
        "Black leather wallet"]
    assert [i["title"] for i in list_items(search="reading room", db_path=tmp_db)] == [
        "Library book — chemistry"]
    assert list_items(search="spaceship", db_path=tmp_db) == []

    # combined filters
    assert [i["title"] for i in list_items(
        type="found", status="open", location_like="library", db_path=tmp_db)] == [
        "Library book — chemistry"]

    # limit / offset
    assert len(list_items(limit=2, db_path=tmp_db)) == 2
    assert len(list_items(limit=2, offset=2, db_path=tmp_db)) == 2


def test_update_item_status_and_claim_note(tmp_db):
    item_id = _add(tmp_db)
    assert update_item_status(item_id, "pending_verification",
                              "Proof: photo of wallet", tmp_db) is True
    item = get_item(item_id, tmp_db)
    assert item["status"] == "pending_verification"
    assert item["claim_note"] == "Proof: photo of wallet"

    assert update_item_status(item_id, "recovered", "", tmp_db) is True
    item = get_item(item_id, tmp_db)
    assert item["status"] == "recovered"
    assert item["claim_note"] == ""

    assert update_item_status(999999, "recovered", "", tmp_db) is False


def test_delete_item(tmp_db):
    item_id = _add(tmp_db)
    assert delete_item(item_id, tmp_db) is True
    assert get_item(item_id, tmp_db) is None
    assert delete_item(item_id, tmp_db) is False
    assert delete_item(999999, tmp_db) is False


def test_embedding_round_trip(tmp_db):
    item_id = _add(tmp_db)
    assert get_embedding(item_id, tmp_db) is None

    rng = np.random.default_rng(0)
    vec = rng.random(512, dtype=np.float32)
    raw = vec.tobytes()
    assert len(raw) == 512 * 4

    assert set_embedding(item_id, raw, tmp_db) is True
    stored = get_embedding(item_id, tmp_db)
    assert stored == raw
    assert np.array_equal(np.frombuffer(stored, dtype=np.float32), vec)
    assert set_embedding(999999, raw, tmp_db) is False


def test_count_by_status_on_seeded_data(seeded_db):
    counts = count_by_status(seeded_db["db_path"])
    assert counts["lost_open"] == 6
    assert counts["found_open"] == 6
    assert counts["total"] == 12
    assert counts["recovered"] == 0
    assert counts["pending"] == 0
    assert counts["rejected"] == 0


def test_count_by_status_after_transitions(seeded_db):
    db = seeded_db["db_path"]
    items = list_items(type="lost", status="open", db_path=db)
    update_item_status(items[0]["id"], "recovered", "", db)
    update_item_status(items[1]["id"], "pending_verification", "note", db)
    counts = count_by_status(db)
    assert counts["lost_open"] == 4
    assert counts["found_open"] == 6
    assert counts["recovered"] == 1
    assert counts["pending"] == 1
    assert counts["total"] == 12
