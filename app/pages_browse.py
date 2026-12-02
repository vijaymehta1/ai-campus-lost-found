"""Browse Items page: filters + grid of item cards."""
from datetime import date

import streamlit as st

from src.config import CATEGORIES, STATUSES
from src.db import list_items

from app.ui_helpers import item_card


def render() -> None:
    st.header("Browse Items")
    st.write("Every report on campus, newest first. Use the filters to "
             "narrow it down.")

    col_a, col_b, col_c = st.columns(3)
    with col_a:
        type_choice = st.selectbox("Type", ["All", "Lost", "Found"])
        status_choice = st.selectbox(
            "Status", ["All"] + [s.replace("_", " ").title() for s in STATUSES])
    with col_b:
        category_choice = st.selectbox("Category", ["All"] + CATEGORIES)
        location_text = st.text_input("Location contains", "")
    with col_c:
        date_from = st.date_input("From date", value=None)
        date_to = st.date_input("To date", value=None)
    search_text = st.text_input(
        "Search title / description / location", "")

    status_map = {s.replace("_", " ").title(): s for s in STATUSES}
    items = list_items(
        type=None if type_choice == "All" else type_choice.lower(),
        status=None if status_choice == "All" else status_map[status_choice],
        category=None if category_choice == "All" else category_choice,
        location_like=location_text.strip() or None,
        date_from=date_from.isoformat() if date_from else None,
        date_to=date_to.isoformat() if date_to else None,
        search=search_text.strip() or None,
        limit=100,
    )

    if not items:
        st.info("Nothing matches these filters. Try clearing a filter.")
        return

    st.caption(f"{len(items)} item(s)")
    for row_start in range(0, len(items), 2):
        cols = st.columns(2)
        for offset, col in enumerate(cols):
            idx = row_start + offset
            if idx >= len(items):
                break
            item = items[idx]
            with col:
                item_card(item)
                with st.expander("Full details"):
                    st.write(f"**Title:** {item.get('title', '')}")
                    st.write(f"**Type:** {item.get('type', '').title()}")
                    st.write(f"**Category:** {item.get('category', '')}")
                    st.write(f"**Description:** {item.get('description') or '—'}")
                    st.write(f"**Location:** {item.get('location', '')}")
                    st.write(
                        f"**Date:** {item.get('date_seen', '')} "
                        f"{item.get('time_seen', '')}"
                    )
                    st.write(f"**Status:** {item.get('status', '')}")
                    st.write("Contact hidden — use Claim an Item.")
                    if item.get("type") == "found" and \
                            item.get("status") == "open":
                        if st.button("Claim this item",
                                     key=f"browse_claim_{item.get('id')}"):
                            st.session_state["claim_item_id"] = item.get("id")
                            st.session_state["nav_request"] = "Claim an Item"
                            st.rerun()
