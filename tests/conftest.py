"""Shared fixtures for the AI Campus Lost & Found test suite.

All fixtures use tmp_path — the real data/ directory is never touched.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.db import init_db  # noqa: E402
from src.seed import seed_demo  # noqa: E402


@pytest.fixture
def tmp_db(tmp_path):
    """An empty, initialised database in a temp directory."""
    db = tmp_path / "test.db"
    init_db(db)
    return db


@pytest.fixture
def tmp_uploads(tmp_path):
    """An empty temp uploads directory."""
    d = tmp_path / "uploads"
    d.mkdir()
    return d


@pytest.fixture
def seeded_db(tmp_path):
    """A temp DB seeded with the 12 demo items (+ their images).

    Returns {"db_path": Path, "upload_dir": Path}.
    """
    db = tmp_path / "test.db"
    uploads = tmp_path / "uploads"
    n = seed_demo(db, uploads)
    assert n == 12
    return {"db_path": db, "upload_dir": uploads}


@pytest.fixture
def seed_image(seeded_db):
    """Absolute path of a real seed image (found item: blue water bottle)."""
    return str(seeded_db["upload_dir"] / "seed-2.png")
