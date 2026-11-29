"""Receptionist dashboard: add/edit records without viewing sensitive or masked data."""

import streamlit as st


def render(user: dict) -> None:
    st.header("Receptionist Dashboard")
    st.info("Add / edit patient forms are implemented in Phase 6.")
