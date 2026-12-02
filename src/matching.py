"""CLIP image-similarity matching engine (free tools only).

Uses the free open sentence-transformers model ``clip-ViT-B-32``
(512-dim, L2-normalised embeddings) when available, and falls back to a
pure-python text/category heuristic when the model cannot load or no
query image is supplied. Every public function is defensive: none of
them raises.
"""
import re
from pathlib import Path
from typing import Optional

import numpy as np

from .config import BASE_DIR, DEFAULT_MATCH_THRESHOLD, EMBEDDING_DIM
from .db import get_item, list_items, set_embedding  # noqa: F401  (get_item kept for UI use)

MODE_CLIP = "clip"
MODE_FALLBACK = "fallback"

_MODEL_NAME = "clip-ViT-B-32"

_EMBEDDER = None
_EMBEDDER_TRIED = False
LAST_ERROR: Optional[str] = None

_STOPWORDS = frozenset({
    "a", "an", "the", "and", "or", "of", "in", "on", "at", "to", "for",
    "with", "by", "from", "is", "are", "was", "were", "it", "its", "this",
    "that", "my", "i", "lost", "found", "please", "near", "under",
})


def _tokens(text: str) -> set:
    """Lowercased word tokens with stopwords removed."""
    if not text:
        return set()
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _STOPWORDS}


def _normalise(vec: np.ndarray) -> np.ndarray:
    """Return a float32 L2-normalised copy (zero vector stays zero)."""
    arr = np.asarray(vec, dtype=np.float32).reshape(-1)
    norm = float(np.linalg.norm(arr))
    if norm == 0.0:
        return arr
    return (arr / norm).astype(np.float32)


def load_embedder():
    """Lazy singleton: load ``SentenceTransformer('clip-ViT-B-32')`` once.

    On ANY exception returns None and records the error string in
    module-level ``LAST_ERROR``. Never raises. The
    ``sentence_transformers`` import lives inside this function so that
    importing ``src.matching`` never fails when the ML stack is absent.
    """
    global _EMBEDDER, _EMBEDDER_TRIED, LAST_ERROR
    if _EMBEDDER is not None:
        return _EMBEDDER
    if _EMBEDDER_TRIED:
        return None
    _EMBEDDER_TRIED = True
    try:
        from sentence_transformers import SentenceTransformer

        _EMBEDDER = SentenceTransformer(_MODEL_NAME)
    except Exception as exc:  # noqa: BLE001 - any load failure -> fallback
        LAST_ERROR = str(exc)
        _EMBEDDER = None
    return _EMBEDDER


def get_mode() -> str:
    """'clip' if the embedder loaded successfully, else 'fallback'."""
    try:
        return MODE_CLIP if load_embedder() is not None else MODE_FALLBACK
    except Exception:  # noqa: BLE001 - never raises
        return MODE_FALLBACK


def embed_pil_image(img) -> Optional[np.ndarray]:
    """L2-normalised float32 512-dim vector for a PIL Image, or None.

    Returns None if the model is unavailable or the image cannot be
    encoded. Never raises.
    """
    try:
        embedder = load_embedder()
        if embedder is None:
            return None
        if img is None:
            return None
        vec = embedder.encode(img, convert_to_numpy=True,
                              normalize_embeddings=True)
        arr = _normalise(np.asarray(vec, dtype=np.float32))
        if arr.size == 0:
            return None
        return arr
    except Exception:  # noqa: BLE001 - any encode failure -> None
        return None


def embed_image(image_path: str) -> Optional[np.ndarray]:
    """L2-normalised float32 512-dim vector for an image file, or None.

    Returns None if the model is unavailable or the file is unreadable.
    Never raises.
    """
    try:
        if not image_path:
            return None
        from PIL import Image

        with Image.open(image_path) as img:
            img = img.convert("RGB")
            # encode while the file handle is open; copy so close is safe
            return embed_pil_image(img.copy())
    except Exception:  # noqa: BLE001 - unreadable file / no model -> None
        return None


def cosine_similarity(a, b) -> float:
    """Cosine similarity in [-1, 1]; zero vectors return 0.0. Pure numpy."""
    try:
        va = np.asarray(a, dtype=np.float32).reshape(-1)
        vb = np.asarray(b, dtype=np.float32).reshape(-1)
        if va.size == 0 or vb.size == 0 or va.size != vb.size:
            return 0.0
        na = float(np.linalg.norm(va))
        nb = float(np.linalg.norm(vb))
        if na == 0.0 or nb == 0.0:
            return 0.0
        return float(np.clip(float(np.dot(va, vb)) / (na * nb), -1.0, 1.0))
    except Exception:  # noqa: BLE001 - never raises
        return 0.0


def _decode_embedding(raw) -> Optional[np.ndarray]:
    """Decode a stored embedding (bytes or ndarray) to a float32 vector."""
    try:
        if raw is None:
            return None
        if isinstance(raw, np.ndarray):
            arr = raw.astype(np.float32).reshape(-1)
        elif isinstance(raw, (bytes, bytearray, memoryview)):
            arr = np.frombuffer(bytes(raw), dtype=np.float32).reshape(-1)
        else:
            return None
        if arr.size != EMBEDDING_DIM:
            return None
        return arr
    except Exception:  # noqa: BLE001 - bad stored value -> skip candidate
        return None


def rank_matches(query_embedding, candidates: list, threshold=0.30) -> list:
    """Rank candidates by cosine similarity to the query embedding.

    Candidates are item dicts (from ``src.db.list_items``) each with an
    'embedding' key (bytes or None). Candidates without a usable
    embedding are skipped. Keeps score >= threshold, sorted by score
    desc; each returned dict is a copy with an added 'score' float.
    Never raises on a bad candidate — skips it.
    """
    results = []
    try:
        if query_embedding is None:
            return []
        q = np.asarray(query_embedding, dtype=np.float32).reshape(-1)
        if q.size == 0:
            return []
        for cand in candidates or []:
            try:
                if not isinstance(cand, dict):
                    continue
                emb = _decode_embedding(cand.get("embedding"))
                if emb is None:
                    continue
                score = cosine_similarity(q, emb)
                if score >= threshold:
                    item = dict(cand)
                    item["score"] = float(score)
                    results.append(item)
            except Exception:  # noqa: BLE001 - skip bad candidate
                continue
    except Exception:  # noqa: BLE001 - never raises
        return []
    results.sort(key=lambda d: d["score"], reverse=True)
    return results


def text_fallback_score(query_title, query_description, query_category,
                        candidate: dict) -> float:
    """Heuristic text/category score in [0, 1] — no ML.

    - Category exact match: 0.5
    - Title token overlap (Jaccard on lowercased word tokens,
      stopwords removed): up to 0.3
    - Description token overlap (same Jaccard): up to 0.2
    """
    try:
        score = 0.0
        cand = candidate or {}
        q_cat = (query_category or "").strip().lower()
        c_cat = (cand.get("category") or "").strip().lower()
        if q_cat and c_cat and q_cat == c_cat:
            score += 0.5

        q_title = _tokens(query_title or "")
        c_title = _tokens(cand.get("title") or "")
        if q_title and c_title:
            j = len(q_title & c_title) / len(q_title | c_title)
            score += 0.3 * j

        q_desc = _tokens(query_description or "")
        c_desc = _tokens(cand.get("description") or "")
        if q_desc and c_desc:
            j = len(q_desc & c_desc) / len(q_desc | c_desc)
            score += 0.2 * j

        return float(min(max(score, 0.0), 1.0))
    except Exception:  # noqa: BLE001 - never raises
        return 0.0


def _resolve_image_path(db_path, image_path: str) -> Optional[str]:
    """Resolve a stored (usually relative) image_path to a real file.

    Seed/demo rows store paths like ``uploads/seed-1.png`` relative to
    the database's directory (or ``data/`` for the default DB).
    """
    try:
        if not image_path:
            return None
        p = Path(image_path)
        if p.is_absolute() and p.exists():
            return str(p)
        db_dir = Path(db_path).parent if db_path else BASE_DIR / "data"
        for base in (db_dir, BASE_DIR / "data", BASE_DIR):
            candidate = base / p
            if candidate.exists():
                return str(candidate)
        if p.exists():
            return str(p)
        return None
    except Exception:  # noqa: BLE001 - never raises
        return None


def _text_rank(query_title, query_description, query_category,
               candidates, threshold, limit):
    """Rank candidates by text_fallback_score; returns (results, note)."""
    scored = []
    for cand in candidates or []:
        try:
            score = text_fallback_score(query_title, query_description,
                                        query_category, cand)
            if score >= threshold:
                item = dict(cand)
                item["score"] = float(score)
                scored.append(item)
        except Exception:  # noqa: BLE001 - skip bad candidate
            continue
    scored.sort(key=lambda d: d["score"], reverse=True)
    return scored[:limit]


def find_matches(db_path, query_type, image_path=None, title='',
                 description='', category=None, location=None,
                 date_seen=None, threshold=0.30, limit=10) -> dict:
    """Find opposite-type open items matching a lost/found query.

    Returns ``{'mode': 'clip'|'fallback', 'results': [...], 'note': str}``.
    In clip mode results are ranked by CLIP image similarity; in
    fallback mode by the text/category heuristic. ``location`` is
    accepted but intentionally NOT used as a filter: a lost item and
    its matching found report almost always name different places
    (lost in the Library, found in the Canteen), so filtering on it
    hides the correct item. Never raises — on total failure returns
    an empty fallback result with the reason.
    """
    try:
        threshold = float(threshold) if threshold is not None else DEFAULT_MATCH_THRESHOLD
        limit = int(limit) if limit else 10
        opposite = {"lost": "found", "found": "lost"}.get(
            (query_type or "").strip().lower())
        if opposite is None:
            return {"mode": MODE_FALLBACK, "results": [],
                    "note": f"Fallback text/category search — unknown query type "
                            f"'{query_type}' (expected 'lost' or 'found')."}

        # NOTE: no location filter here — see the docstring. The old
        # location LIKE filter silently excluded the correct item
        # before any scoring ran, so an identical item returned nothing.
        candidates = list_items(type=opposite, status="open",
                                category=category or None,
                                limit=1000, db_path=db_path)

        # --- CLIP path: needs the model AND a query image. ---
        query_emb = None
        embedder = None
        if image_path:
            embedder = load_embedder()
            if embedder is not None:
                resolved_query = _resolve_image_path(db_path, image_path)
                query_emb = embed_image(resolved_query or image_path)

        if query_emb is not None:
            # Lazily compute + store embeddings for candidates that have
            # an image file but no stored embedding (best effort).
            for cand in candidates:
                try:
                    if cand.get("embedding") is None and cand.get("image_path"):
                        resolved = _resolve_image_path(db_path, cand["image_path"])
                        if resolved:
                            emb = embed_image(resolved)
                            if emb is not None:
                                set_embedding(cand["id"], emb.tobytes(), db_path)
                                cand["embedding"] = emb.tobytes()
                except Exception:  # noqa: BLE001 - skip, keep going
                    continue
            results = rank_matches(query_emb, candidates, threshold)
            # Candidates without a photo have no embedding and would be
            # invisible in CLIP mode even when their title/description
            # match exactly — score those by text instead and merge in.
            seen_ids = {it.get("id") for it in results}
            for cand in candidates:
                if cand.get("id") in seen_ids:
                    continue
                if _decode_embedding(cand.get("embedding")) is not None:
                    continue
                score = text_fallback_score(title, description, category, cand)
                if score >= threshold:
                    item = dict(cand)
                    item["score"] = float(score)
                    results.append(item)
            results.sort(key=lambda d: d["score"], reverse=True)
            return {
                "mode": MODE_CLIP,
                "results": results[:limit],
                "note": ("CLIP image similarity — scores are similarity, "
                         "not certainty. Higher is a closer visual match. "
                         "Items without a photo are scored by "
                         "title/description instead."),
            }

        # --- Fallback path: no query image, or model unavailable. ---
        if image_path and embedder is None:
            reason = LAST_ERROR or "model could not be loaded"
            why = f"CLIP model unavailable ({reason})"
        elif image_path:
            why = "the query image could not be read, so image matching was skipped"
        else:
            why = "no query image was provided"
        results = _text_rank(title, description, category, candidates,
                             threshold, limit)
        return {
            "mode": MODE_FALLBACK,
            "results": results,
            "note": ("Fallback text/category search — " + why +
                     ". Scores come from title/description/category overlap, "
                     "not image similarity."),
        }
    except Exception as exc:  # noqa: BLE001 - never raises
        return {"mode": MODE_FALLBACK, "results": [],
                "note": f"Fallback text/category search — matching failed ({exc})."}


def ensure_embeddings(db_path, limit=50) -> int:
    """Compute + store embeddings for up to ``limit`` open items that
    lack them and have an image file. Returns the count stored; returns
    0 (never raises) if the model is unavailable.
    """
    try:
        if load_embedder() is None:
            return 0
        stored = 0
        # Fetch a generous pool; only items missing embeddings count
        # against the limit.
        items = list_items(status="open", limit=1000, db_path=db_path)
        for item in items:
            if stored >= int(limit):
                break
            try:
                if item.get("embedding") is not None:
                    continue
                if not item.get("image_path"):
                    continue
                resolved = _resolve_image_path(db_path, item["image_path"])
                if not resolved:
                    continue
                emb = embed_image(resolved)
                if emb is None:
                    continue
                if set_embedding(item["id"], emb.tobytes(), db_path):
                    stored += 1
            except Exception:  # noqa: BLE001 - skip item, keep going
                continue
        return stored
    except Exception:  # noqa: BLE001 - never raises
        return 0
