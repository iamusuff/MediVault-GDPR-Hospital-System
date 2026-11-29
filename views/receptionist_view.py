"""Receptionist dashboard: add/edit records without viewing sensitive or masked data."""

import streamlit as st

import auth
import database as db
from views.common import basic_df, log_view_once
from views.patient_forms import add_patient_form, edit_patient_form, show_flash


def render(user: dict) -> None:
    auth.require_permission(user, "view_basic")
    st.header("🗂️ Receptionist Dashboard")
    st.info("🔒 You can register and update patients, but personal data (names, contacts, "
            "diagnoses) is never displayed to this role, not even in masked form.")
    show_flash()

    rows = db.get_patients()
    tab_add, tab_edit, tab_list = st.tabs(["➕ Add patient", "✏️ Edit patient", "📄 Registered records"])
    with tab_add:
        add_patient_form(user)
    with tab_edit:
        edit_patient_form(user, [r["patient_id"] for r in rows])
    with tab_list:
        st.subheader("📄 Registered records")
        st.caption("Administrative metadata only, no personal data.")
        log_view_once(user, "recep_list", f"Viewed registered-records list ({len(rows)} records, no PII)")
        st.dataframe(basic_df(rows), hide_index=True)
