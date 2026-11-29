"""
views/patient_forms.py - Add / Edit / Delete forms shared by Admin and Receptionist.

Every form:
  1. checks the RBAC permission server-side (auth.require_permission)
  2. validates all input (validation.py)
  3. writes encrypted values (database.py -> Fernet)
  4. appends an audit-log entry that contains NO personal data, only IDs
     (data minimization: the log itself must not leak patient identities)
"""

import streamlit as st

import audit
import auth
import database as db
import gdpr
import security
import ui
import validation


def flash(message: str, kind: str = "success") -> None:
    """Show a message after st.rerun() (see show_flash)."""
    st.session_state["flash_msg"] = (kind, message)


def show_flash() -> None:
    item = st.session_state.pop("flash_msg", None)
    if item:
        kind, message = item
        getattr(st, kind)(message)


def add_patient_form(user: dict) -> None:
    auth.require_permission(user, "add_patient")
    with st.form("add_patient_form", clear_on_submit=True):
        ui.card_header("Register a new patient", "Encrypted on save and pseudonymized automatically.")
        name = st.text_input("Full name", placeholder="e.g. Hamza Khan", key="add_name")
        contact = st.text_input("Contact number", placeholder="e.g. 0300-1234567", key="add_contact")
        diagnosis = st.text_area("Diagnosis", placeholder="e.g. Hypertension", max_chars=200, key="add_diag")
        consent = st.checkbox(
            "The patient has given informed consent for their data to be processed "
            "for treatment purposes (GDPR Art. 6 & 7).", key="add_consent"
        )
        submitted = st.form_submit_button("Save patient", type="primary", key="add_submit")

    if not submitted:
        return
    clean, errors = validation.validate_patient(name, contact, diagnosis)
    if not consent:
        errors.append("Patient consent is required before personal data can be stored.")
    if errors:
        for err in errors:
            st.error(err)
        return

    patient_id = db.add_patient(clean["name"], clean["contact"], clean["diagnosis"],
                                consent_given=True, added_by=user["user_id"],
                                retention_days=gdpr.get_retention_days())
    audit.log_action(user["user_id"], user["role"], audit.ADD,
                     f"Added patient #{patient_id} (encrypted at rest, auto-pseudonymized)")
    flash(f"Patient #{patient_id} saved securely (encrypted and pseudonymized).")
    st.rerun()


def edit_patient_form(user: dict, patient_ids: list) -> None:
    auth.require_permission(user, "edit_patient")
    if not patient_ids:
        st.info("No patient records exist yet.")
        return
    with st.form("edit_patient_form", clear_on_submit=True):
        ui.card_header("Update a patient record", "Current values stay hidden. Fill in only what changes; "
                       "blank fields keep their value.")
        patient_id = st.selectbox("Patient ID", patient_ids, key="edit_id")
        name = st.text_input("New full name", key="edit_name")
        contact = st.text_input("New contact number", key="edit_contact")
        diagnosis = st.text_area("New diagnosis", max_chars=200, key="edit_diag")
        submitted = st.form_submit_button("Update record", type="primary", key="edit_submit")

    if not submitted:
        return
    clean, errors = validation.validate_patient(name, contact, diagnosis, partial=True)
    if all(v is None for v in clean.values()):
        st.warning("Nothing to update. Fill in at least one field.")
        return
    if errors:
        for err in errors:
            st.error(err)
        return

    changed = db.update_patient(patient_id, **clean)
    audit.log_action(user["user_id"], user["role"], audit.UPDATE,
                     f"Updated patient #{patient_id}: fields changed = {', '.join(changed)}")
    flash(f"Patient #{patient_id} updated ({', '.join(changed)}).")
    st.rerun()


def delete_patient_form(user: dict, rows: list) -> None:
    """Admin only: GDPR Art. 17 right to erasure."""
    auth.require_permission(user, "delete_patient")
    if not rows:
        st.info("No patient records exist.")
        return
    labels = {r["patient_id"]: f"#{r['patient_id']} - {security.safe_decrypt(r['name'])}" for r in rows}
    with st.form("delete_patient_form", clear_on_submit=True):
        ui.card_header("Erase a patient record", "Right to erasure (GDPR Art. 17). Permanent, and recorded in the audit log.",
                       ui.badge("warn", "Irreversible"))
        patient_id = st.selectbox("Patient", list(labels), format_func=labels.get, key="del_id")
        confirm = st.checkbox("I confirm this erasure is permanent and was requested/authorised.", key="del_confirm")
        submitted = st.form_submit_button("Erase record", key="del_submit")

    if not submitted:
        return
    if not confirm:
        st.error("Please tick the confirmation box to erase the record.")
        return
    if db.delete_patient(patient_id):
        audit.log_action(user["user_id"], user["role"], audit.DELETE,
                         f"Erased patient #{patient_id} (GDPR Art. 17 right to erasure)")
        flash(f"Patient #{patient_id} permanently erased.")
    else:
        flash(f"Patient #{patient_id} no longer exists.", "warning")
    st.rerun()
