"""Claim an Item page: start a claim; shows pending claims.

Admin approve/reject actions live ONLY on the Admin page, not here.
Raw contact details are never displayed on this page.
"""
import streamlit as st

from src.db import list_items, update_item_status

from app.ui_helpers import item_card, masked_contact_line


def render() -> None:
    st.header("Claim an Item")
    st.write(
        "Found your item? Pick it below and tell us how you will prove "
        "it is yours. The campus office verifies every claim before "
        "handing an item over."
    )

    open_items = list_items(status="open", limit=100)
    if not open_items:
        st.info("There are no open items to claim right now.")
    else:
        labels = [
            f"#{it['id']} — {it['title']} ({it['type']}, {it['location']})"
            for it in open_items
        ]
        preselected = st.session_state.pop("claim_item_id", None)
        default_index = 0
        if preselected is not None:
            for i, it in enumerate(open_items):
                if it["id"] == preselected:
                    default_index = i
                    break
        choice = st.selectbox("Pick the item", labels, index=default_index)
        item = open_items[labels.index(choice)]

        item_card(item)
        st.caption(masked_contact_line(item))

        with st.form(key="claim_form"):
            st.checkbox(
                "I confirm this item is mine (or I am claiming it on "
                "behalf of its owner). *",
                key="claim_confirm",
            )
            proof = st.text_area(
                "How will you prove it is yours? *",
                placeholder="e.g. I can describe the contents / show the "
                            "purchase bill / unlock the phone.",
                max_chars=500,
            )
            submit = st.form_submit_button("Submit claim")

        if submit:
            errors = []
            if not st.session_state.get("claim_confirm"):
                errors.append("Please tick the confirmation checkbox.")
            if len(proof.strip()) < 10:
                errors.append(
                    "Please explain how you will prove ownership "
                    "(at least 10 characters).")
            if errors:
                for err in errors:
                    st.error(err)
            else:
                ok = update_item_status(
                    item["id"], "pending_verification",
                    claim_note=proof.strip())
                if ok:
                    st.success(
                        f"Claim submitted for item #{item['id']}. "
                        "Status is now Pending Verification. The campus "
                        "office will contact you after checking your proof."
                    )
                    st.rerun()
                else:
                    st.error("Could not submit the claim. Please try again.")

    # --- pending claims ---------------------------------------------------
    st.divider()
    st.subheader("Pending claims")
    pending = list_items(status="pending_verification", limit=50)
    if not pending:
        st.caption("No claims are waiting for verification.")
    else:
        for it in pending:
            with st.container(border=True):
                st.write(f"**#{it['id']} — {it['title']}** "
                         f"({it['type']}, {it['location']})")
                st.write(f"Claim note: {it.get('claim_note') or '—'}")
                st.caption(
                    "Approval happens on the Admin Dashboard after the "
                    "campus office checks the proof.")
