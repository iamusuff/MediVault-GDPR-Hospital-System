"""
views/common.py - Helpers shared by the role dashboards:
  * building role-appropriate DataFrames (raw / anonymized / basic)
  * logging a "view" once per session (Streamlit reruns the script on every
    click, so without this a single page view would create dozens of log rows)
  * CSV conversion for exports
"""

from datetime import datetime

import pandas as pd
import streamlit as st

import audit
import config
import security


def log_view_once(user: dict, key: str, details: str) -> None:
    """Write a 'view' audit entry the first time this page/mode is shown in the session."""
    seen = st.session_state.setdefault("logged_views", set())
    if key not in seen:
        audit.log_action(user["user_id"], user["role"], audit.VIEW, details)
        seen.add(key)


def raw_df(rows: list) -> pd.DataFrame:
    """Decrypted view (Admin only - caller must check 'view_raw')."""
    return pd.DataFrame([{
        "Patient ID": r["patient_id"],
        "Name": security.safe_decrypt(r["name"]),
        "Contact": security.safe_decrypt(r["contact"]),
        "Diagnosis": security.safe_decrypt(r["diagnosis"]),
        "Pseudonym": r["anonymized_name"] or "Pending",
        "Masked contact": r["anonymized_contact"] or "Pending",
        "Date added": r["date_added"],
        "Last modified": r["last_modified"] or "-",
        "Retention until": r["retention_until"],
        "Consent": "Yes" if r["consent_given"] else "No",
    } for r in rows])


def anonymized_df(rows: list, only_anonymized: bool = True) -> pd.DataFrame:
    """Anonymized view: name pseudonymized, contact masked, diagnosis generalized to a category.

    Records that have not been anonymized yet are excluded (only_anonymized=True),
    so a doctor can never see a record whose identity is not yet masked."""
    data = []
    for r in rows:
        if r["anonymized_name"] is None and only_anonymized:
            continue
        data.append({
            "Pseudonym": r["anonymized_name"] or "Pending",
            "Contact": r["anonymized_contact"] or "Pending",
            "Diagnosis category": (r["anonymized_diagnosis"] or "[REDACTED]") if r["anonymized_name"] else "[REDACTED]",
            "Date added": r["date_added"],
        })
    return pd.DataFrame(data, columns=["Pseudonym", "Contact", "Diagnosis category", "Date added"])


def basic_df(rows: list) -> pd.DataFrame:
    """Receptionist view: no personal data at all, real or masked."""
    return pd.DataFrame([{
        "Patient ID": r["patient_id"],
        "Date added": r["date_added"],
        "Last modified": r["last_modified"] or "-",
        "Consent recorded": "Yes" if r["consent_given"] else "No",
    } for r in rows], columns=["Patient ID", "Date added", "Last modified", "Consent recorded"])


def to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


ACTION_LABELS = {
    "login": "Signed in", "login_failed": "Failed sign-in", "login_blocked": "Sign-in blocked",
    "account_locked": "Account locked", "logout": "Signed out", "session_timeout": "Session expired",
    "access_denied": "Access denied", "view": "Viewed data", "add": "Patient added",
    "update": "Record updated", "delete": "Record erased", "anonymize": "Data anonymized",
    "decrypt": "Record decrypted", "export": "Data exported", "backup": "Backup created",
    "purge": "Expired records purged", "consent": "Privacy notice", "verify_log": "Log verified",
    "system_init": "System initialised", "error": "Error",
}


def humanize_action(action: str) -> str:
    return ACTION_LABELS.get(action, action.replace("_", " ").capitalize())


def relative_time(timestamp: str, now=None) -> str:
    """'just now', '5m ago', '3h ago', '2d ago' (exact time is in the audit log)."""
    now = now or datetime.now()
    secs = (now - datetime.strptime(timestamp, config.TS_FORMAT)).total_seconds()
    if secs < 60:
        return "just now"
    if secs < 3600:
        return f"{int(secs // 60)}m ago"
    if secs < 86400:
        return f"{int(secs // 3600)}h ago"
    return f"{int(secs // 86400)}d ago"
