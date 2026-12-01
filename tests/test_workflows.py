"""End-to-end workflow tests on a temp DB (seed -> report -> match ->
claim -> recover -> delete -> reset)."""
import inspect

from src.db import (
    add_item,
    count_by_status,
    delete_item,
    get_item,
    list_items,
    update_item_status,
)
from src.matching import find_matches
from src.seed import reset_demo, seed_demo
from src.validation import mask_contact


def test_end_to_end_workflow(tmp_path):
    db = tmp_path / "test.db"
    uploads = tmp_path / "uploads"

    # seed -> 12 items (6 lost open / 6 found open)
    assert seed_demo(db, uploads) == 12
    counts = count_by_status(db)
    assert counts["lost_open"] == 6
    assert counts["found_open"] == 6
    assert counts["total"] == 12
    # seeding again without force adds nothing
    assert seed_demo(db, uploads) == 0

    # add a lost item + a matching found item
    lost_id = add_item(
        db, type="lost", title="Green notebook", category="Books/Notes",
        description="Green spiral notebook", location="Library",
        date_seen="2026-11-30", time_seen="10:00",
        contact="9876543210", status="open")
    found_id = add_item(
        db, type="found", title="Green notebook", category="Books/Notes",
        description="Green spiral notebook found on a table",
        location="Library", date_seen="2026-11-30", time_seen="11:00",
        contact="9123456780", status="open")
    assert count_by_status(db)["total"] == 14

    # find_matches (text mode — no image supplied)
    result = find_matches(
        db, query_type="lost", title="Green notebook",
        description="Green spiral notebook", category="Books/Notes")
    assert result["mode"] == "fallback"
    assert any(r["id"] == found_id for r in result["results"])
    assert all(r["type"] == "found" for r in result["results"])

    # claim flow: open -> pending_verification -> recovered
    assert update_item_status(
        found_id, "pending_verification",
        "Proof: photo of the notebook cover", db) is True
    item = get_item(found_id, db)
    assert item["status"] == "pending_verification"
    assert item["claim_note"] == "Proof: photo of the notebook cover"
    # a claimed item is no longer an open match candidate
    result = find_matches(
        db, query_type="lost", title="Green notebook",
        description="Green spiral notebook", category="Books/Notes")
    assert all(r["id"] != found_id for r in result["results"])

    assert update_item_status(found_id, "recovered", "", db) is True
    assert get_item(found_id, db)["status"] == "recovered"
    counts = count_by_status(db)
    assert counts["recovered"] == 1
    assert counts["found_open"] == 6  # the 6 seed found items are untouched

    # delete the lost report
    assert delete_item(lost_id, db) is True
    assert get_item(lost_id, db) is None

    # reset_demo leaves 0 items and removes the seed images
    reset = reset_demo(db, uploads)
    assert reset["items_deleted"] == 13  # 12 seed + 1 recovered found item
    assert reset["files_deleted"] == 12
    assert list_items(db_path=db) == []
    assert count_by_status(db)["total"] == 0
    assert list(uploads.glob("seed-*.png")) == []


def test_public_projection_never_shows_raw_contact(tmp_path):
    """The UI masks contacts: mask_contact is what the UI renders,
    never the raw value."""
    from src.db import init_db
    from app.ui_helpers import item_card, masked_contact_line

    db = tmp_path / "test.db"
    init_db(db)
    item_id = add_item(
        db, type="lost", title="Black leather wallet", category="Wallet/Purse",
        description="Black wallet", location="Library",
        date_seen="2026-11-30", time_seen="15:30",
        contact="9876543210", status="open")
    item = get_item(item_id, db)
    contact = item["contact"]
    assert contact == "9876543210"

    masked = mask_contact(contact)
    assert masked == "98***"
    assert masked != contact  # masked form is what the UI uses

    # the claim-flow contact line renders the masked form only
    line = masked_contact_line(item)
    assert "98***" in line
    assert "9876543210" not in line

    # the public item card never reads the contact field at all
    # (its docstring mentions the word, so check for field access instead)
    card_source = inspect.getsource(item_card)
    assert 'item.get("contact"' not in card_source
    assert "item['contact']" not in card_source
    assert '["contact"]' not in card_source

    # empty contact stays empty (no leak, no crash)
    assert mask_contact("") == ""
    assert masked_contact_line({**item, "contact": ""}) == "No contact on file."
