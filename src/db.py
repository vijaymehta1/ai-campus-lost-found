"""SQLite storage layer (stdlib sqlite3 only).

One short-lived connection per call: simple and Streamlit-safe.
All queries are parameterised — never string-format SQL.
"""
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Union

from .config import DB_PATH

_COLUMNS = (
    "id", "type", "title", "category", "description", "location",
    "date_seen", "time_seen", "contact", "status", "image_path",
    "embedding", "claim_note", "created_at", "updated_at",
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_conn(db_path: Union[str, Path] = DB_PATH) -> sqlite3.Connection:
    path = Path(db_path)
    if path.parent and str(path.parent) not in ("", "."):
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Union[str, Path] = DB_PATH) -> None:
    conn = get_conn(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                type TEXT NOT NULL,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                description TEXT,
                location TEXT,
                date_seen TEXT,
                time_seen TEXT,
                contact TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'open',
                image_path TEXT,
                embedding BLOB,
                claim_note TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_items_type_status ON items (type, status)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_items_category ON items (category)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_items_date_seen ON items (date_seen)")
        conn.commit()
    finally:
        conn.close()


def _row_to_dict(row: sqlite3.Row) -> dict:
    return {col: row[col] for col in _COLUMNS if col in row.keys()}


def add_item(db_path_or_conn=None, **fields) -> int:
    """Insert an item. Accepts a connection or a db path as first arg.

    Usage: add_item(conn, title=..., ...) or add_item(db_path, ...)
    or add_item(title=...) (uses default DB_PATH).
    """
    if db_path_or_conn is None:
        db_path_or_conn = DB_PATH
    own_conn = not isinstance(db_path_or_conn, sqlite3.Connection)
    conn = get_conn(db_path_or_conn) if own_conn else db_path_or_conn
    try:
        now = _utc_now()
        data = {
            "type": fields.get("type"),
            "title": fields.get("title"),
            "category": fields.get("category"),
            "description": fields.get("description", ""),
            "location": fields.get("location", ""),
            "date_seen": fields.get("date_seen", ""),
            "time_seen": fields.get("time_seen", ""),
            "contact": fields.get("contact", ""),
            "status": fields.get("status", "open"),
            "image_path": fields.get("image_path"),
            "embedding": fields.get("embedding"),
            "claim_note": fields.get("claim_note", ""),
            "created_at": now,
            "updated_at": now,
        }
        cols = ", ".join(data.keys())
        placeholders = ", ".join("?" for _ in data)
        cur = conn.execute(
            f"INSERT INTO items ({cols}) VALUES ({placeholders})",
            list(data.values()),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        if own_conn:
            conn.close()


def get_item(item_id: int, db_path: Union[str, Path] = DB_PATH) -> Optional[dict]:
    conn = get_conn(db_path)
    try:
        row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
        return _row_to_dict(row) if row else None
    finally:
        conn.close()


def list_items(
    type: Optional[str] = None,
    status: Optional[str] = None,
    category: Optional[str] = None,
    location_like: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    db_path: Union[str, Path] = DB_PATH,
) -> list:
    query = "SELECT * FROM items WHERE 1=1"
    params: list = []
    if type:
        query += " AND type = ?"
        params.append(type)
    if status:
        query += " AND status = ?"
        params.append(status)
    if category:
        query += " AND category = ?"
        params.append(category)
    if location_like:
        query += " AND location LIKE ? COLLATE NOCASE"
        params.append(f"%{location_like}%")
    if date_from:
        query += " AND date_seen >= ?"
        params.append(date_from)
    if date_to:
        query += " AND date_seen <= ?"
        params.append(date_to)
    if search:
        query += " AND (title LIKE ? COLLATE NOCASE OR description LIKE ? COLLATE NOCASE OR location LIKE ? COLLATE NOCASE)"
        params.extend([f"%{search}%"] * 3)
    query += " ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    conn = get_conn(db_path)
    try:
        rows = conn.execute(query, params).fetchall()
        return [_row_to_dict(r) for r in rows]
    finally:
        conn.close()


def update_item_status(item_id: int, status: str, claim_note: str = "",
                       db_path: Union[str, Path] = DB_PATH) -> bool:
    conn = get_conn(db_path)
    try:
        cur = conn.execute(
            "UPDATE items SET status = ?, claim_note = ?, updated_at = ? WHERE id = ?",
            (status, claim_note, _utc_now(), item_id),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def delete_item(item_id: int, db_path: Union[str, Path] = DB_PATH) -> bool:
    conn = get_conn(db_path)
    try:
        cur = conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def set_embedding(item_id: int, embedding: bytes,
                  db_path: Union[str, Path] = DB_PATH) -> bool:
    conn = get_conn(db_path)
    try:
        cur = conn.execute(
            "UPDATE items SET embedding = ?, updated_at = ? WHERE id = ?",
            (sqlite3.Binary(embedding), _utc_now(), item_id),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def get_embedding(item_id: int, db_path: Union[str, Path] = DB_PATH) -> Optional[bytes]:
    conn = get_conn(db_path)
    try:
        row = conn.execute(
            "SELECT embedding FROM items WHERE id = ?", (item_id,)
        ).fetchone()
        if row is None or row["embedding"] is None:
            return None
        return bytes(row["embedding"])
    finally:
        conn.close()


def count_by_status(db_path: Union[str, Path] = DB_PATH) -> dict:
    conn = get_conn(db_path)
    try:
        rows = conn.execute(
            "SELECT type, status, COUNT(*) AS n FROM items GROUP BY type, status"
        ).fetchall()
    finally:
        conn.close()
    counts = {
        "lost_open": 0, "found_open": 0, "recovered": 0,
        "pending": 0, "rejected": 0, "total": 0,
    }
    for row in rows:
        n = row["n"]
        counts["total"] += n
        if row["status"] == "open" and row["type"] == "lost":
            counts["lost_open"] += n
        elif row["status"] == "open" and row["type"] == "found":
            counts["found_open"] += n
        elif row["status"] == "recovered":
            counts["recovered"] += n
        elif row["status"] == "pending_verification":
            counts["pending"] += n
        elif row["status"] == "rejected":
            counts["rejected"] += n
    return counts
