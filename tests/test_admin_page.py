"""Regression test: the Admin Dashboard must render fully.

On 2026-12-02 the live Admin page crashed on st.bar_chart (altair
import raises TypeError on the Streamlit Cloud Python 3.14 runtime),
which hid every control below the chart — including Reset demo data.
The chart is now a plain table, so the page must render without any
exception and the reset controls must be present.
"""
from streamlit.testing.v1 import AppTest


def test_admin_dashboard_renders_reset_controls():
    at = AppTest.from_file("streamlit_app.py", default_timeout=300)
    at.session_state["page"] = "Admin Dashboard"
    at.run()
    assert not at.exception
    assert "Demo data" in [s.value for s in at.subheader]
    assert "Reset demo data" in [b.label for b in at.button]
