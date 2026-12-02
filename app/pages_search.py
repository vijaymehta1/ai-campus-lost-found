"""AI Search page: image + text matching against the opposite side."""
import tempfile
from datetime import date
from pathlib import Path

import streamlit as st

from src.config import CATEGORIES, DATA_DIR, DB_PATH, DEFAULT_MATCH_THRESHOLD
from src.db import get_item
from src.validation import validate_image_bytes

from app.ui_helpers import item_card


def _run_search(query_type: str, image_path, title: str, description: str,
                category, location: str, date_seen: str,
                threshold: float) -> dict:
    """Call the matching engine. Any model failure falls back to a
    clear banner instead of crashing the page."""
    from src.matching import find_matches

    return find_matches(
        DB_PATH,
        query_type=query_type,
        image_path=image_path,
        title=title,
        description=description,
        category=category,
        location=location,
        date_seen=date_seen,
        threshold=threshold,
        limit=10,
    )


def _store_prefill(item: dict) -> None:
    """Prefill the search form from a just-reported item."""
    st.session_state["search_nonce"] = st.session_state.get("search_nonce", 0) + 1
    st.session_state["search_defaults"] = {
        "title": item.get("title", ""),
        "description": item.get("description", ""),
        "category": item.get("category") or "Other",
        "location": item.get("location", ""),
        "date_seen": item.get("date_seen", "") or None,
        "image_path": item.get("image_path") or None,
    }


def render() -> None:
    st.header("AI Search")
    st.write(
        "Upload a photo and/or describe the item. The AI compares it "
        "against reports on the other side and ranks the closest matches."
    )

    # --- prefill from a just-submitted report ---------------------------
    prefill_id = st.session_state.pop("search_for_item_id", None)
    if prefill_id is not None:
        item = get_item(prefill_id)
        if item is not None:
            _store_prefill(item)
            st.session_state["search_query_type"] = item.get("type", "lost")
            st.info(
                f"Searching for matches to your report "
                f"#{prefill_id} — “{item.get('title', '')}”."
            )

    nonce = st.session_state.get("search_nonce", 0)
    defaults = st.session_state.get("search_defaults", {})
    saved_query_type = st.session_state.pop("search_query_type", None)

    mode_choice = st.radio(
        "What are you looking for?",
        ["I lost something", "I found something"],
        index=0 if saved_query_type in (None, "lost") else 1,
        horizontal=True,
        key=f"search_mode_{nonce}",
    )
    query_type = "lost" if mode_choice == "I lost something" else "found"
    other_side = "found items" if query_type == "lost" else "lost reports"

    uploaded = st.file_uploader(
        "Photo of the item (optional)",
        type=["jpg", "jpeg", "png", "webp"],
        help="A clear photo gives the best matches. You can also search "
             "with text only.",
        key=f"search_image_{nonce}",
    )
    col_a, col_b = st.columns(2)
    with col_a:
        title = st.text_input(
            "Title", value=defaults.get("title", ""),
            placeholder="e.g. Black leather wallet",
            key=f"search_title_{nonce}",
        )
        category = st.selectbox(
            "Category (optional)",
            ["Any"] + CATEGORIES,
            index=(["Any"] + CATEGORIES).index(defaults.get("category", "Any"))
            if defaults.get("category") in CATEGORIES else 0,
            key=f"search_category_{nonce}",
        )
        location = st.text_input(
            "Location", value=defaults.get("location", ""),
            placeholder="Where was it lost / found?",
            key=f"search_location_{nonce}",
        )
    with col_b:
        description = st.text_area(
            "Description", value=defaults.get("description", ""),
            placeholder="Colour, brand, size, distinguishing marks…",
            key=f"search_desc_{nonce}",
        )
        date_default = None
        if defaults.get("date_seen"):
            try:
                date_default = date.fromisoformat(defaults["date_seen"])
            except ValueError:
                date_default = None
        date_seen = st.date_input(
            "Date (optional)", value=date_default,
            key=f"search_date_{nonce}",
        )
        threshold = st.slider(
            "Similarity threshold", 0.10, 0.90, DEFAULT_MATCH_THRESHOLD,
            step=0.05,
            help="Only matches scoring above this are shown. Lower it to "
                 "see more (but less certain) matches.",
            key=f"search_threshold_{nonce}",
        )

    find = st.button("Find matches", type="primary", key=f"search_go_{nonce}")

    # --- run the search --------------------------------------------------
    if find:
        image_path = None
        tmp_path = None
        prefill_image = defaults.get("image_path")
        if uploaded is not None:
            data = uploaded.getvalue()
            ok, err = validate_image_bytes(data, uploaded.name)
            if not ok:
                st.error(err)
                return
            suffix = Path(uploaded.name).suffix or ".jpg"
            with tempfile.NamedTemporaryFile(
                    delete=False, suffix=suffix, dir="/tmp") as tmp:
                tmp.write(data)
                tmp_path = tmp.name
            image_path = tmp_path
        elif prefill_image:
            candidate = DATA_DIR / prefill_image
            if candidate.exists():
                image_path = str(candidate)

        if not image_path and not (title.strip() or description.strip()):
            st.warning(
                "Upload a photo or type a title/description to search.")
            return

        with st.spinner("AI is comparing images…"):
            st.caption(
                "Note: the first search loads the AI model and can take "
                "about 35 seconds. Later searches are faster."
            )
            try:
                result = _run_search(
                    query_type, image_path, title.strip(),
                    description.strip(),
                    None if category == "Any" else category,
                    location.strip() or None,
                    date_seen.isoformat() if date_seen else None,
                    threshold,
                )
                st.session_state["search_results"] = result
            except Exception as exc:
                st.session_state.pop("search_results", None)
                st.error(
                    "AI search is unavailable right now "
                    f"({exc}). Try Browse Items instead — it lists every "
                    "report without AI matching."
                )
                return
        st.rerun()

    # --- show stored results ---------------------------------------------
    result = st.session_state.get("search_results")
    if not result:
        return

    mode = result.get("mode", "fallback")
    note = result.get("note", "")
    if mode == "clip":
        st.success(f"Mode: CLIP (AI image + text matching). {note}")
    else:
        st.warning(f"Mode: Fallback (text search). {note}")

    results = result.get("results", [])
    if not results:
        st.info(
            "No matches above the threshold — try lowering it or check "
            "Browse Items."
        )
        return

    st.subheader(f"{len(results)} match(es) among {other_side}")
    for item in results:
        item_card(item, show_score=True)
        if st.button(
            "This could be mine — start claim",
            key=f"claim_{item.get('id')}",
        ):
            st.session_state["claim_item_id"] = item.get("id")
            st.session_state["nav_request"] = "Claim an Item"
            st.rerun()
