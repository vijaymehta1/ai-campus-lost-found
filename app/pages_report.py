"""Report Lost / Report Found form (shared by both pages)."""
from datetime import date

import streamlit as st

from src.config import CATEGORIES, DATA_DIR, DB_PATH, MAX_IMAGE_BYTES
from src.db import add_item
from src.images import make_thumbnail, save_upload
from src.validation import clean_text, validate_image_bytes, validate_report

_IMAGE_HELP = "JPG, JPEG, PNG or WebP, up to 5 MB."


def report_form(item_type: str) -> None:
    """Render the report form for a lost or found item."""
    verb = "lost" if item_type == "lost" else "found"
    st.header(f"Report {verb.title()}")
    st.write(
        "Fill in as much detail as you can. The more detail you give, "
        "the better the AI search can match it."
    )

    with st.form(key=f"report_{item_type}", clear_on_submit=False):
        uploaded = st.file_uploader(
            "Photo of the item (optional)", type=["jpg", "jpeg", "png", "webp"],
            help=_IMAGE_HELP,
        )
        title = st.text_input("Title *", max_chars=100,
                              placeholder="e.g. Black leather wallet")
        category = st.selectbox("Category *", CATEGORIES)
        description = st.text_area(
            "Description", max_chars=1000,
            placeholder="Colour, brand, size, anything that identifies it.",
        )
        location = st.text_input("Location *", max_chars=120,
                                 placeholder="e.g. Library, 2nd floor")
        col_date, col_time = st.columns(2)
        with col_date:
            date_seen = st.date_input("Date *", value=date.today())
        with col_time:
            time_seen = st.time_input("Time (optional)", value=None)
        contact = st.text_input(
            "Contact (optional)",
            placeholder="Phone number or email",
            help="Your contact is never shown publicly. It is only used "
                 "by the campus office to reach you about a match.",
        )
        confirm = st.checkbox(
            "I confirm this is my item / I found this item and will hand "
            "it to the campus office. *"
        )
        submitted = st.form_submit_button(f"Submit {verb.title()} Report")

    if not submitted:
        return

    # --- validation -----------------------------------------------------
    errors = []
    if not confirm:
        errors.append("Please tick the confirmation checkbox to submit.")
    fields = {
        "type": item_type,
        "title": clean_text(title, 100),
        "category": category,
        "description": clean_text(description, 1000),
        "location": clean_text(location, 120),
        "date_seen": date_seen.isoformat() if date_seen else "",
        "time_seen": time_seen.strftime("%H:%M") if time_seen else "",
        "contact": clean_text(contact, 120),
    }
    errors.extend(validate_report(fields))

    image_bytes = None
    image_name = None
    if uploaded is not None:
        image_bytes = uploaded.getvalue()
        image_name = uploaded.name
        ok, err = validate_image_bytes(image_bytes, image_name)
        if not ok:
            errors.append(err)
        elif len(image_bytes) > MAX_IMAGE_BYTES:
            errors.append("Image is too large. Maximum is 5 MB.")

    if errors:
        for err in errors:
            st.error(err)
        return

    # --- save -----------------------------------------------------------
    image_path = None
    try:
        if image_bytes is not None:
            image_path = save_upload(image_bytes, image_name)
            try:
                make_thumbnail(DATA_DIR / image_path)
            except Exception:
                pass  # thumbnail is optional; the full image still works
        item_id = add_item(
            DB_PATH,
            type=item_type,
            title=fields["title"],
            category=fields["category"],
            description=fields["description"],
            location=fields["location"],
            date_seen=fields["date_seen"],
            time_seen=fields["time_seen"],
            contact=fields["contact"],
            status="open",
            image_path=image_path,
        )
    except Exception as exc:  # keep the page alive on a storage failure
        st.error(f"Could not save the report: {exc}")
        return

    st.success(f"Report submitted. Your item ID is **#{item_id}**.")
    st.info("Keep the item ID safe — you will need it when you claim the item.")
    if st.button("Find matches with AI Search", key=f"to_search_{item_type}"):
        st.session_state["search_for_item_id"] = item_id
        st.session_state["nav_request"] = "AI Search"
        st.rerun()
