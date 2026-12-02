"""Streamlit entry point: navigation, AI mode badge, home page, footer."""
import streamlit as st

from src.db import count_by_status, init_db
from src.seed import seed_demo

from app import pages_admin, pages_browse, pages_claim, pages_report, pages_search

PAGES = [
    "Home",
    "Report Lost",
    "Report Found",
    "AI Search",
    "Browse Items",
    "Claim an Item",
    "Admin Dashboard",
]


def _ai_mode() -> str:
    """'clip' when the AI model is available, else 'fallback'.
    Never raises — any failure means the fallback label."""
    try:
        from src.matching import get_mode
        mode = get_mode()
        return mode if mode in ("clip", "fallback") else "fallback"
    except Exception:
        return "fallback"


@st.cache_resource(show_spinner=False)
def _cached_ai_mode() -> str:
    return _ai_mode()


def _home() -> None:
    st.title("AI Campus Lost & Found")
    st.write(
        "Lost something on campus — or found something that is not yours? "
        "Report it here. The AI compares photos and descriptions to match "
        "lost items with found ones, and the campus office verifies every "
        "claim before handing an item over."
    )

    counts = count_by_status()
    col_a, col_b, col_c = st.columns(3)
    col_a.metric("Lost — open", counts["lost_open"])
    col_b.metric("Found — open", counts["found_open"])
    col_c.metric("Recovered", counts["recovered"])

    st.subheader("How it works")
    step_a, step_b, step_c = st.columns(3)
    step_a.markdown("**1. Report**\n\nReport a lost or found item "
                    "with a photo and a short description.")
    step_b.markdown("**2. AI Search**\n\nThe AI compares images and text "
                    "and ranks the closest matches.")
    step_c.markdown("**3. Claim**\n\nStart a claim with your proof of "
                    "ownership. The campus office verifies it.")

    if counts["total"] == 0:
        st.divider()
        st.write("The database is empty. You can load fictional demo data "
                 "to try the app out.")
        if st.button("Load demo data"):
            n = seed_demo()
            st.success(f"Loaded {n} fictional demo items.")
            st.rerun()
        st.caption("Demo data is fictional — names and items are made up.")
    if st.button("Browse all items", key="home_browse_all"):
        st.session_state["nav_request"] = "Browse Items"
        st.rerun()


def main() -> None:
    st.set_page_config(
        page_title="AI Campus Lost & Found", layout="wide")
    init_db()

    st.sidebar.title("AI Campus Lost & Found")
    mode = _cached_ai_mode()
    if mode == "clip":
        st.sidebar.success("AI mode: CLIP")
    else:
        st.sidebar.warning("AI mode: Fallback (text search)")

    st.session_state.setdefault("page", "Home")
    # Apply a pending navigation request BEFORE the radio widget below
    # is created. A widget's session-state key cannot be assigned after
    # the widget exists (StreamlitAPIException), so in-app buttons
    # request navigation via "nav_request" and it is applied here.
    pending = st.session_state.pop("nav_request", None)
    if pending in PAGES:
        st.session_state["page"] = pending
    page = st.sidebar.radio("Navigate", PAGES, key="page")

    if page == "Home":
        _home()
    elif page == "Report Lost":
        pages_report.report_form("lost")
    elif page == "Report Found":
        pages_report.report_form("found")
    elif page == "AI Search":
        pages_search.render()
    elif page == "Browse Items":
        pages_browse.render()
    elif page == "Claim an Item":
        pages_claim.render()
    elif page == "Admin Dashboard":
        pages_admin.render()

    st.divider()
    st.caption(
        "Privacy: contact details are never shown publicly. "
        "Similarity scores are similarity, not certainty."
    )


if __name__ == "__main__":
    main()
