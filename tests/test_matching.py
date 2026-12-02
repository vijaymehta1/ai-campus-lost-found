"""Tests for src/matching.py — CLIP similarity, ranking, find_matches."""
import numpy as np
import pytest
from PIL import Image

import src.matching as matching
from src.matching import (
    cosine_similarity,
    find_matches,
    rank_matches,
    text_fallback_score,
)


def _emb(vec):
    return np.asarray(vec, dtype=np.float32).tobytes()


def test_cosine_similarity_identical_is_one():
    v = np.array([1.0, 2.0, 3.0], dtype=np.float32)
    assert cosine_similarity(v, v) == pytest.approx(1.0)


def test_cosine_similarity_orthogonal_is_zero():
    a = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    b = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    assert cosine_similarity(a, b) == pytest.approx(0.0)


def test_cosine_similarity_zero_vector_is_zero():
    zero = np.zeros(3, dtype=np.float32)
    v = np.array([1.0, 2.0, 3.0], dtype=np.float32)
    assert cosine_similarity(zero, v) == 0.0
    assert cosine_similarity(v, zero) == 0.0
    assert cosine_similarity(zero, zero) == 0.0


def test_cosine_similarity_opposite_is_minus_one():
    a = np.array([1.0, 0.0], dtype=np.float32)
    b = np.array([-1.0, 0.0], dtype=np.float32)
    assert cosine_similarity(a, b) == pytest.approx(-1.0)


def test_rank_matches_sorts_desc_applies_threshold_skips_bad():
    # NOTE: stored embeddings must be 512-dim (EMBEDDING_DIM), else skipped.
    def vec512(x, y):
        v = np.zeros(512, dtype=np.float32)
        v[0], v[1] = x, y
        return v

    query = vec512(1.0, 0.0)
    candidates = [
        {"id": 1, "title": "A", "embedding": _emb(vec512(1.0, 0.0))},   # 1.0
        {"id": 2, "title": "B", "embedding": _emb(vec512(0.0, 1.0))},   # 0.0
        {"id": 3, "title": "C", "embedding": _emb(vec512(0.8, 0.6))},   # 0.8
        {"id": 4, "title": "D", "embedding": None},                      # skipped
        {"id": 5, "title": "E", "embedding": b"garbage-bytes"},          # skipped
        {"id": 6, "title": "F", "embedding": _emb([1.0, 0.0])},          # wrong dim, skipped
        {"id": 7, "title": "G", "embedding": _emb(vec512(0.3, 0.6))},    # ~0.447
        "not-a-dict",                                                     # skipped
    ]
    results = rank_matches(query, candidates, threshold=0.50)
    assert [r["id"] for r in results] == [1, 3]
    assert results[0]["score"] == pytest.approx(1.0)
    assert results[1]["score"] == pytest.approx(0.8)
    # original candidate dicts are not mutated
    assert "score" not in candidates[0]

    # lower threshold keeps the ~0.447 candidate too, still sorted desc
    results = rank_matches(query, candidates, threshold=0.30)
    assert [r["id"] for r in results] == [1, 3, 7]
    assert results[0]["score"] > results[1]["score"] > results[2]["score"]
    assert results[2]["score"] == pytest.approx(0.3 / np.sqrt(0.45))
    results = rank_matches(query, candidates, threshold=0.50)
    assert [r["id"] for r in results] == [1, 3]
    assert results[0]["score"] == pytest.approx(1.0)
    assert results[1]["score"] == pytest.approx(0.8)
    # original candidate dicts are not mutated
    assert "score" not in candidates[0]

    # lower threshold keeps the 0.4-ish candidate too, still sorted desc
    results = rank_matches(query, candidates, threshold=0.30)
    assert [r["id"] for r in results] == [1, 3, 7]
    assert results[0]["score"] > results[1]["score"] > results[2]["score"]

    assert rank_matches(None, candidates) == []
    assert rank_matches(query, []) == []


def test_text_fallback_score_identical_beats_unrelated():
    candidate_same = {
        "title": "Black leather wallet",
        "description": "Black leather wallet with cash",
        "category": "Wallet/Purse",
    }
    candidate_other = {
        "title": "Blue water bottle",
        "description": "Blue steel water bottle",
        "category": "Water Bottle",
    }
    identical = text_fallback_score(
        "Black leather wallet", "Black leather wallet with cash",
        "Wallet/Purse", candidate_same)
    unrelated = text_fallback_score(
        "Black leather wallet", "Black leather wallet with cash",
        "Wallet/Purse", candidate_other)
    assert identical == pytest.approx(1.0)
    assert unrelated == pytest.approx(0.0)
    assert identical > unrelated

    # category match alone is worth 0.5
    partial = text_fallback_score(
        "Something else entirely", "Nothing in common here",
        "Wallet/Purse", candidate_same)
    assert partial == pytest.approx(0.5)


def test_find_matches_clip_mode_on_seeded_db(seeded_db, seed_image):
    """CLIP path: real seed image as query, opposite-type open items only."""
    result = find_matches(
        seeded_db["db_path"], query_type="lost", image_path=seed_image,
        title="Blue water bottle", description="Blue steel water bottle",
        threshold=0.30)
    assert result["mode"] == "clip", f"expected clip mode, got: {result}"
    assert result["results"], "identical seed image should match itself"
    assert all(-1.0 <= r["score"] <= 1.0 for r in result["results"])
    assert all(r["type"] == "found" for r in result["results"])
    assert all(r["status"] == "open" for r in result["results"])
    scores = [r["score"] for r in result["results"]]
    assert scores == sorted(scores, reverse=True)
    top = result["results"][0]
    assert top["title"] == "Blue water bottle"
    assert top["score"] > 0.9  # same image file -> near-identical embedding


def test_find_matches_threshold_099_returns_zero(seeded_db, tmp_path):
    """A noise image is nothing like any placeholder, even at 0.99."""
    rng = np.random.default_rng(7)
    arr = rng.integers(0, 256, size=(480, 640, 3), dtype=np.uint8)
    noise_path = tmp_path / "noise.png"
    Image.fromarray(arr).save(noise_path)
    result = find_matches(
        seeded_db["db_path"], query_type="lost", image_path=str(noise_path),
        title="Random noise", threshold=0.99)
    assert result["mode"] == "clip"
    assert result["results"] == []


def test_find_matches_no_image_text_query_does_not_crash(seeded_db):
    result = find_matches(
        seeded_db["db_path"], query_type="lost",
        title="Black umbrella", description="Black folding umbrella",
        threshold=0.30)
    assert result["mode"] == "fallback"
    assert isinstance(result["results"], list)
    assert all(0.0 <= r["score"] <= 1.0 for r in result["results"])
    assert any(r["title"] == "Black umbrella" for r in result["results"])
    assert all(r["type"] == "found" for r in result["results"])


def test_find_matches_location_difference_does_not_hide_match(seeded_db):
    """Regression (2026-12-02): the old location LIKE filter excluded the
    correct item before scoring — a found bottle in the Gym never matched
    a search that named a different location, even with identical title."""
    result = find_matches(
        seeded_db["db_path"], query_type="lost",
        title="Blue water bottle", description="Blue steel water bottle",
        category="Water Bottle", location="New Hostel", threshold=0.30)
    assert result["mode"] == "fallback"
    assert any(r["title"] == "Blue water bottle" for r in result["results"])


def test_find_matches_clip_mode_includes_text_identical_item_without_image(
        seeded_db, seed_image):
    """Regression (2026-12-02): in CLIP mode a text-identical found item
    with no photo was silently dropped (no embedding to rank)."""
    from src.db import add_item

    add_item(seeded_db["db_path"], type="found",
             title="Blue water bottle",
             description="Blue steel water bottle",
             category="Water Bottle", location="Canteen",
             date_seen="2026-12-02", image_path=None)
    result = find_matches(
        seeded_db["db_path"], query_type="lost", image_path=seed_image,
        title="Blue water bottle", description="Blue steel water bottle",
        category="Water Bottle", threshold=0.30)
    assert result["mode"] == "clip"
    titles = [r["title"] for r in result["results"]]
    assert titles.count("Blue water bottle") == 2


def test_find_matches_unknown_type_does_not_crash(seeded_db):
    result = find_matches(seeded_db["db_path"], query_type="stolen",
                          title="wallet")
    assert result["mode"] == "fallback"
    assert result["results"] == []


def test_find_matches_model_failure_falls_back(seeded_db, seed_image, monkeypatch):
    """Model unavailable -> mode 'fallback', text results, no exception."""
    monkeypatch.setattr(matching, "_EMBEDDER", None)
    monkeypatch.setattr(matching, "_EMBEDDER_TRIED", False)
    monkeypatch.setattr(matching, "load_embedder", lambda: None)
    result = find_matches(
        seeded_db["db_path"], query_type="lost", image_path=seed_image,
        title="Blue water bottle", description="Blue steel water bottle",
        category="Water Bottle", threshold=0.30)
    assert result["mode"] == "fallback"
    assert isinstance(result["results"], list)
    assert "Fallback" in result["note"]
    assert "CLIP model unavailable" in result["note"]
    # text fallback still finds the water bottle by title/category
    assert any(r["title"] == "Blue water bottle" for r in result["results"])
