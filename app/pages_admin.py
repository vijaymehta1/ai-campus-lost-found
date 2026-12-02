"""Admin Dashboard: password-gated management view.

The password comes ONLY from the LOSTFOUND_ADMIN_PASSWORD environment
variable — it is never hard-coded. If the variable is not set, the
dashboard opens in DEMO MODE with a clear banner (demo only).
"""
import os
from collections import Counter

import streamlit as st

from src.config import ADMIN_PASSWORD_ENV, STATUSES
from src.db import count_by_status, delete_item, get_item, list_items, update_item_status
from src.seed import reset_demo, seed_demo

from app.ui_helpers import item_card


def _admin_unlocked() -> bool:
    """True when the admin gate is passed (or no password is configured)."""
    configured = os.environ.get(ADMIN_PASSWORD_ENV)
    if not configured:
        st.warning(
            "DEMO MODE — no admin password configured. "
            "Set the LOSTFOUND_ADMIN_PASSWORD environment variable in "
            "production; anyone can open this dashboard until then."
        )
        return True
    if st.session_state.get("admin_ok"):
        return True
    st.write("This dashboard is protected. Enter the admin password.")
    password = st.text_input("Admin password", type="password",
                             key="admin_password")
    if st.button("Unlock dashboard"):
        if password == configured:
            st.session_state["admin_ok"] = True
            st.rerun()
        else:
            st.error("Wrong password.")
    return False


def render() -> None:
    st.header("Admin Dashboard")
    if not _admin_unlocked():
        return

    counts = count_by_status()
    col_a, col_b, col_c, col_d = st.columns(4)
    col_a.metric("Lost — open", counts["lost_open"])
    col_b.metric("Found — open", counts["found_open"])
    col_c.metric("Recovered", counts["recovered"])
    col_d.metric("Pending verification", counts["pending"])

    # --- items by category ----------------------------------------------
    # Rendered as a plain table on purpose: st.bar_chart imports altair,
    # which crashes on the Streamlit Cloud Python 3.14 runtime (TypeError
    # in altair's TypedDict definitions), and that exception used to hide
    # every control below it, including Reset demo data. A table can
    # never do that; the try/except keeps the page alive regardless.
    all_items = list_items(limit=1000)
    if all_items:
        by_category = Counter(it.get("category", "Other") for it in all_items)
        st.subheader("Items by category")
        try:
            st.dataframe(
                [
                    {"Category": cat, "Items": count}
                    for cat, count in by_category.most_common()
                ],
                width="stretch",
                hide_index=True,
            )
        except Exception:
            for cat, count in by_category.most_common():
                st.write(f"{cat}: {count}")

    # --- recent items -----------------------------------------------------
    st.subheader("Recent items")
    recent = list_items(limit=10)
    if recent:
        st.dataframe(
            [
                {
                    "ID": it["id"],
                    "Type": it["type"],
                    "Title": it["title"],
                    "Category": it["category"],
                    "Location": it["location"],
                    "Date": it["date_seen"],
                    "Status": it["status"],
                }
                for it in recent
            ],
            width="stretch",
            hide_index=True,
        )
    else:
        st.caption("No items yet.")

    # --- per-item management ----------------------------------------------
    st.subheader("Manage an item")
    manageable = list_items(limit=100)
    if manageable:
        labels = [
            f"#{it['id']} — {it['title']} ({it['type']}, {it['status']})"
            for it in manageable
        ]
        choice = st.selectbox("Select item", labels, key="admin_item")
        item = manageable[labels.index(choice)]
        item_card(item)
        new_status = st.selectbox(
            "Change status", STATUSES,
            index=STATUSES.index(item["status"])
            if item["status"] in STATUSES else 0,
            key="admin_status",
        )
        col_x, col_y = st.columns(2)
        with col_x:
            if st.button("Update status", key="admin_update"):
                if update_item_status(item["id"], new_status):
                    st.success(
                        f"Item #{item['id']} status set to {new_status}.")
                    st.rerun()
                else:
                    st.error("Status update failed.")
        with col_y:
            confirm_delete = st.checkbox(
                f"Yes, delete item #{item['id']} permanently",
                key="admin_delete_confirm",
            )
            if st.button("Delete item", key="admin_delete"):
                if not confirm_delete:
                    st.error("Tick the confirm checkbox first.")
                elif delete_item(item["id"]):
                    st.success(f"Item #{item['id']} deleted.")
                    st.rerun()
                else:
                    st.error("Delete failed.")
    else:
        st.caption("No items to manage.")

    # --- demo data ---------------------------------------------------------
    st.divider()
    st.subheader("Demo data")
    st.caption(
        "Note: Streamlit Cloud storage is ephemeral — data stored here "
        "can be lost when the app restarts or redeploys."
    )
    col_s, col_r = st.columns(2)
    with col_s:
        if st.button("Seed demo data"):
            n = seed_demo()
            if n == 0:
                st.info("Demo data already present (database is not empty).")
            else:
                st.success(f"Added {n} fictional demo items.")
                st.rerun()
    with col_r:
        confirm_reset = st.checkbox(
            "Yes, delete ALL items and demo images", key="admin_reset_confirm")
        if st.button("Reset demo data"):
            if not confirm_reset:
                st.error("Tick the confirm checkbox first.")
            else:
                result = reset_demo()
                st.success(
                    f"Removed {result['items_deleted']} item(s) and "
                    f"{result['files_deleted']} demo image file(s).")
                st.rerun()

    # --- item lookup (for verifying a claim) -------------------------------
    st.divider()
    st.subheader("Look up an item by ID")
    lookup_id = st.number_input("Item ID", min_value=1, step=1,
                                key="admin_lookup")
    if st.button("Look up"):
        found = get_item(int(lookup_id))
        if found is None:
            st.error(f"No item with ID {int(lookup_id)}.")
        else:
            item_card(found)
            st.caption(f"Claim note: {found.get('claim_note') or '—'}")
