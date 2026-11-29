"""Doctor dashboard: anonymized (pseudonymized) patient data only."""

import streamlit as st

import audit
import auth
import database as db
from views.common import anonymized_df, log_view_once


def render(user: dict) -> None:
    auth.require_permission(user, "view_anonymized")
    st.header("🩺 Doctor Dashboard")
    st.info("🔒 You are viewing **pseudonymized** records. Patient names and contact numbers "
            "are masked; diagnoses are shown for treatment purposes only (GDPR Art. 9(2)(h)).")

    rows = db.get_patients()
    df = anonymized_df(rows, only_anonymized=True)
    pending = sum(1 for r in rows if r["anonymized_name"] is None)

    c1, c2 = st.columns(2)
    c1.metric("Records available", len(df))
    c2.metric("Awaiting anonymization", pending)
    if pending:
        st.caption(f"⏳ {pending} newly migrated record(s) are hidden until the administrator "
                   "anonymizes them.")

    search = st.text_input("🔍 Search by pseudonym or diagnosis", placeholder="e.g. ANON_1003 or asthma")
    if search:
        mask = (df["Pseudonym"].str.contains(search, case=False, regex=False)
                | df["Diagnosis"].str.contains(search, case=False, regex=False))
        df = df[mask]
        if st.session_state.get("doctor_last_search") != search:
            audit.log_action(user["user_id"], user["role"], audit.VIEW,
                             f"Searched anonymized records ({len(df)} match(es))")
            st.session_state["doctor_last_search"] = search

    log_view_once(user, "doctor_records", f"Viewed anonymized patient records ({len(df)} shown)")
    st.dataframe(df, hide_index=True)
