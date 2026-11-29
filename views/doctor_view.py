"""Doctor page: anonymized (pseudonymized) patient data only."""

import streamlit as st

import audit
import auth
import database as db
import ui
from views.common import anonymized_df, log_view_once


def render(user: dict) -> None:
    auth.require_permission(user, "view_anonymized")
    ui.page_header("Patient records",
                   "Anonymized records only: names are pseudonymized, contact numbers masked and diagnoses "
                   "generalized to clinical categories. Exact details stay encrypted.",
                   ui.badge("ok", "Anonymized"))

    rows = db.get_patients()
    df = anonymized_df(rows, only_anonymized=True)
    pending = sum(1 for r in rows if r["anonymized_name"] is None)

    ui.kpi_strip([
        {"label": "Records available", "value": len(df), "note": "Identity masked"},
        {"label": "Awaiting anonymization", "value": pending, "flag": pending > 0,
         "note": "Hidden until masked" if pending else "None pending", "tone": "warn" if pending else ""},
        {"label": "Diagnosis categories", "value": df["Diagnosis category"].nunique() if len(df) else 0},
    ])
    if pending:
        ui.banner("info", f"{pending} newly migrated record(s) are hidden.",
                  "They appear here once the administrator anonymizes them, so an identity is never shown unmasked.")

    with ui.card("doctor_records"):
        c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
        with c1:
            ui.card_header("Anonymized records", "Search by pseudonym or diagnosis category.")
        search = c2.text_input("Search", placeholder="ANON_1003 or respiratory", key="doctor_search",
                               label_visibility="collapsed")
        if search:
            mask = (df["Pseudonym"].str.contains(search, case=False, regex=False)
                    | df["Diagnosis category"].str.contains(search, case=False, regex=False))
            df = df[mask]
            if st.session_state.get("doctor_last_search") != search:
                audit.log_action(user["user_id"], user["role"], audit.VIEW,
                                 f"Searched anonymized records ({len(df)} match(es))")
                st.session_state["doctor_last_search"] = search
        log_view_once(user, "doctor_records", f"Viewed anonymized patient records ({len(df)} shown)")
        st.dataframe(df, hide_index=True)
        st.caption(f"{len(df)} record(s) · every view and search is recorded in the audit log")
