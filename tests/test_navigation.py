"""Regression test: in-app navigation buttons must not crash the app.

The sidebar radio owns session-state key "page", so assigning
st.session_state["page"] after the radio exists raises
StreamlitAPIException. Buttons must request navigation via
"nav_request" instead, and main() applies it before the radio is
created. This test clicks "Browse all items" on Home — the exact
action that crashed the live app on 2026-12-02.
"""
from streamlit.testing.v1 import AppTest


def test_home_browse_all_button_navigates():
    at = AppTest.from_file("streamlit_app.py", default_timeout=300)
    at.run()
    assert not at.exception
    at.button(key="home_browse_all").click().run()
    assert not at.exception
    assert at.sidebar.radio(key="page").value == "Browse Items"
