"""Receptionist pages: register and update patients without viewing sensitive or masked data."""

from datetime import datetime

import streamlit as st

import auth
import database as db
import ui
from views.common import basic_df, log_view_once
from views.patient_forms import add_patient_form, edit_patient_form, show_flash

PRIVACY_NOTE = ("Personal data you enter is encrypted immediately. Names, contacts and diagnoses are never "
                "displayed to this role, not even in masked form.")


def register(user: dict) -> None:
    auth.require_permission(user, "add_patient")
    ui.page_header("Register patient", PRIVACY_NOTE, ui.badge("neutral", "No personal data shown"))
    show_flash()
    _, col, _ = st.columns([0.08, 1, 0.08])
    with col:
        add_patient_form(user)


def update(user: dict) -> None:
    auth.require_permission(user, "edit_patient")
    ui.page_header("Update record", "Choose a patient ID and enter only the values that change. "
                   "Existing values are never shown.")
    show_flash()
    rows = db.get_patients()
    _, col, _ = st.columns([0.08, 1, 0.08])
    with col:
        edit_patient_form(user, [r["patient_id"] for r in rows])


def records(user: dict) -> None:
    auth.require_permission(user, "view_basic")
    ui.page_header("Registered records", "Administrative metadata only: IDs, dates and consent status.")
    rows = db.get_patients()
    today = f"{datetime.now():%Y-%m-%d}"
    ui.kpi_strip([
        {"label": "Registered records", "value": len(rows)},
        {"label": "Added today", "value": sum(1 for r in rows if r["date_added"].startswith(today))},
        {"label": "Consent recorded", "value": f"{sum(1 for r in rows if r['consent_given'])}/{len(rows)}"},
    ])
    log_view_once(user, "recep_list", f"Viewed registered-records list ({len(rows)} records, no PII)")
    with ui.card("recep_records"):
        ui.card_header("Records", "No real or masked personal data is shown to this role.")
        st.dataframe(basic_df(rows), hide_index=True)
