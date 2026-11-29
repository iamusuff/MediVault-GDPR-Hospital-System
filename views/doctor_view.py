"""Doctor dashboard: anonymized patient data only."""

import streamlit as st


def render(user: dict) -> None:
    st.header("Doctor Dashboard")
    st.info("Anonymized patient view is implemented in Phase 6.")
