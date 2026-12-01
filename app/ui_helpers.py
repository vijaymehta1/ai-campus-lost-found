"""Shared UI helpers: status badges and item cards."""
from pathlib import Path

import streamlit as st

from src.config import DATA_DIR, THUMB_DIR
from src.images import placeholder_image
from src.validation import mask_contact

_STATUS_COLOURS = {
    "open": "#1e7d32",
    "pending_verification": "#b26a00",
    "recovered": "#1565c0",
    "rejected": "#616161",
}

_STATUS_LABELS = {
    "open": "Open",
    "pending_verification": "Pending Verification",
    "recovered": "Recovered",
    "rejected": "Rejected",
}


def status_badge(status: str) -> str:
    """Return a small coloured HTML label for an item status."""
    colour = _STATUS_COLOURS.get(status, "#616161")
    label = _STATUS_LABELS.get(status, status.replace("_", " ").title())
    return (
        f'<span style="background-color:{colour};color:white;'
        f'padding:2px 10px;border-radius:12px;font-size:12px;'
        f'font-weight:600;">{label}</span>'
    )


def _image_for_item(item: dict):
    """Resolve the best image for an item: thumbnail, then full image,
    then a runtime placeholder (never crashes on a missing file)."""
    rel = item.get("image_path") or ""
    if rel:
        src = Path(rel)
        if not src.is_absolute():
            # Thumbnail first (smaller, faster), full image as fallback.
            thumb = THUMB_DIR / (Path(rel).stem + "_thumb.jpg")
            if thumb.exists():
                return str(thumb)
            full = DATA_DIR / rel
            if full.exists():
                return str(full)
    return placeholder_image(item.get("title", "Item"),
                             item.get("category", "Other"))


def item_card(item: dict, show_score: bool = False) -> None:
    """Render one item as a bordered card. Contact is never shown here."""
    with st.container(border=True):
        st.image(_image_for_item(item), width="stretch")
        st.markdown(f"**{item.get('title', 'Untitled')}**")
        chips = " &nbsp;|&nbsp; ".join(
            part for part in [
                item.get("category", ""),
                item.get("location", ""),
                item.get("date_seen", ""),
            ] if part
        )
        if chips:
            st.caption(chips)
        st.markdown(
            f"{'Lost' if item.get('type') == 'lost' else 'Found'} &nbsp; "
            f"{status_badge(item.get('status', 'open'))}",
            unsafe_allow_html=True,
        )
        desc = (item.get("description") or "").strip()
        if desc:
            st.caption(desc[:160] + ("…" if len(desc) > 160 else ""))
        if show_score:
            try:
                score = float(item.get("score") or 0.0)
            except (TypeError, ValueError):
                score = 0.0
            score = max(0.0, min(1.0, score))
            st.progress(score)
            st.caption(
                f"Similarity: {score:.2f} — similarity, not a certainty"
            )


def masked_contact_line(item: dict) -> str:
    """Masked contact for display inside the claim flow only."""
    masked = mask_contact(item.get("contact") or "")
    return f"Contact on file: {masked}" if masked else "No contact on file."
