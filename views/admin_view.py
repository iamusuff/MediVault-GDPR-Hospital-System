"""Admin dashboard: full access to raw & anonymized data, audit log, exports, analytics."""

import streamlit as st


def render(user: dict) -> None:
    st.header("Admin Dashboard")
    st.info("Admin features (raw/anonymized data, Anonymize Data, Audit Log, exports, "
            "analytics) are implemented in Phase 6.")
