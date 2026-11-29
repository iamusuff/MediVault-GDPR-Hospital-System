"""
Admin dashboard: full access to raw & anonymized data, the "Anonymize Data"
action, record management, the Integrity Audit Log and backups/exports.
"""

from datetime import datetime

import pandas as pd
import streamlit as st

import audit
import auth
import config
import database as db
import gdpr
from views import analytics_view, gdpr_view
from views.common import anonymized_df, log_view_once, raw_df, to_csv_bytes
from views.patient_forms import (add_patient_form, delete_patient_form, edit_patient_form,
                                 flash, show_flash)


# ---------------------------------------------------------------------------
# Callbacks (run BEFORE the page re-renders, so metrics are always fresh)
# ---------------------------------------------------------------------------
def _anonymize(user: dict) -> None:
    try:
        auth.require_permission(user, "anonymize")
        total = len(db.get_patients())
        newly = db.anonymize_all()
        audit.log_action(user["user_id"], user["role"], audit.ANONYMIZE,
                         f"Anonymized {newly} new record(s); refreshed masks on {total} record(s)")
        flash(f"✅ Anonymization complete: {newly} new record(s) pseudonymized, {total} refreshed.")
    except (auth.AccessDenied, db.DatabaseError) as exc:
        flash(f"Anonymization failed: {exc}", "error")


def _log_export(user: dict, what: str) -> None:
    audit.log_action(user["user_id"], user["role"], audit.EXPORT, f"Downloaded {what}")


# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------
def _records_tab(user: dict, rows: list) -> None:
    mode = st.radio("View mode", ["🕶️ Anonymized", "🔓 Raw (decrypted)"], horizontal=True, key="view_mode")
    if mode.startswith("🔓"):
        auth.require_permission(user, "view_raw")
        purpose = st.selectbox("Purpose of access (required, recorded in the audit log)",
                               config.ACCESS_PURPOSES, index=None, placeholder="Select a purpose...",
                               key="raw_purpose")
        if purpose is None:
            st.info("🔒 State why you need identifiable data before it is revealed.")
        else:
            log_view_once(user, f"admin_raw:{purpose}",
                          f"Viewed RAW decrypted patient data ({len(rows)} records) - purpose: {purpose}")
            st.warning("⚠️ Identifiable personal data is shown. This access and its purpose are logged.")
            st.dataframe(raw_df(rows), hide_index=True)
    else:
        auth.require_permission(user, "view_anonymized")
        log_view_once(user, "admin_anon", f"Viewed anonymized patient data ({len(rows)} records)")
        st.dataframe(anonymized_df(rows, only_anonymized=False), hide_index=True)
        _decrypt_one(user, rows)

    pending = sum(1 for r in rows if r["anonymized_name"] is None)
    st.divider()
    c1, c2 = st.columns([1, 3])
    c1.button("🕶️ Anonymize Data", type="primary", on_click=_anonymize, args=(user,), width="stretch", key="anonymize_btn")
    c2.caption(f"Pseudonymizes names (`ANON_xxxx`) and masks contacts (`XXX-XXX-1234`). "
               f"**{pending}** record(s) currently pending. Original values stay encrypted "
               "(Fernet) and are only visible in raw mode.")


def _decrypt_one(user: dict, rows: list) -> None:
    """BONUS: reversible anonymization. Re-identify ONE record with Fernet,
    only after stating a purpose. The result is shown once (not kept in session)."""
    if not rows:
        return
    with st.expander("🔓 Decrypt & reveal a single record (Fernet reversible anonymization)"):
        labels = {r["patient_id"]: r["anonymized_name"] or f"#{r['patient_id']} (pending)" for r in rows}
        c1, c2 = st.columns(2)
        pid = c1.selectbox("Record", list(labels), format_func=labels.get, key="decrypt_id")
        purpose = c2.selectbox("Purpose", config.ACCESS_PURPOSES, index=None,
                               placeholder="Select a purpose...", key="decrypt_purpose")
        if st.button("Decrypt record", key="decrypt_btn", disabled=purpose is None):
            try:
                rec = gdpr.decrypt_record(user, pid, purpose)
                st.success(f"**{rec['pseudonym'] or '#' + str(rec['patient_id'])}** → "
                           f"**{rec['name']}** · {rec['contact']} · {rec['diagnosis']}")
                st.caption("Shown once for this request. The decryption and its purpose were logged.")
            except ValueError as exc:
                st.error(str(exc))


def _manage_tab(user: dict, rows: list) -> None:
    add_patient_form(user)
    st.divider()
    edit_patient_form(user, [r["patient_id"] for r in rows])
    st.divider()
    delete_patient_form(user, rows)


def _audit_tab(user: dict) -> None:
    auth.require_permission(user, "view_audit_log")
    st.subheader("🔍 Integrity Audit Log")
    st.caption("Append-only (database triggers block UPDATE/DELETE) and hash-chained "
               "(SHA-256). Any tampering is detected by the verification below.")

    logs = audit.get_logs()
    log_view_once(user, "admin_audit", f"Viewed integrity audit log ({len(logs)} entries)")

    # --- chain verification ---
    if st.button("🔗 Verify log integrity", key="verify_btn"):
        auth.require_permission(user, "verify_audit_log")
        ok, total, bad_id, reason = audit.verify_chain()
        audit.log_action(user["user_id"], user["role"], audit.VERIFY_LOG,
                         f"Chain verification: {'PASS' if ok else 'FAIL at #' + str(bad_id)} ({total} entries)")
        if ok:
            st.success(f"✅ Log intact: all {total} entries verified. {reason}.")
        else:
            st.error(f"❌ Tampering detected at log #{bad_id}: {reason}.")

    if not logs:
        st.info("No log entries yet.")
        return
    df = pd.DataFrame(logs)
    df["username"] = df["username"].fillna("(unknown/system)")
    df["role"] = df["role"].fillna("-")
    df["date"] = pd.to_datetime(df["timestamp"]).dt.date

    # --- filters ---
    f1, f2, f3 = st.columns(3)
    users = f1.multiselect("User", sorted(df["username"].unique()))
    actions = f2.multiselect("Action", sorted(df["action"].unique()))
    date_range = f3.date_input("Date range", value=(df["date"].min(), df["date"].max()))
    if users:
        df = df[df["username"].isin(users)]
    if actions:
        df = df[df["action"].isin(actions)]
    if isinstance(date_range, (list, tuple)) and len(date_range) == 2:
        df = df[(df["date"] >= date_range[0]) & (df["date"] <= date_range[1])]

    show_hash = st.checkbox("Show hash-chain columns")
    cols = ["log_id", "timestamp", "username", "role", "action", "details"]
    if show_hash:
        cols += ["prev_hash", "row_hash"]
    st.dataframe(df[cols], hide_index=True)
    st.caption(f"Showing {len(df)} of {len(logs)} entries.")

    # Exports always include the hashes so the chain can be re-verified offline.
    export_cols = ["log_id", "timestamp", "username", "role", "action", "details", "prev_hash", "row_hash"]
    st.download_button("⬇️ Export filtered log (CSV)", to_csv_bytes(df[export_cols]),
                       file_name=f"audit_log_{datetime.now():%Y%m%d_%H%M%S}.csv", mime="text/csv",
                       on_click=_log_export, args=(user, f"audit log CSV ({len(df)} entries)"))


def _export_tab(user: dict, rows: list) -> None:
    auth.require_permission(user, "export_data")
    st.subheader("💾 Backup & Export")
    stamp = f"{datetime.now():%Y%m%d_%H%M%S}"

    st.markdown("**1. Anonymized dataset** (safe to share for analysis)")
    st.download_button("⬇️ Anonymized patients (CSV)", to_csv_bytes(anonymized_df(rows, False)),
                       file_name=f"patients_anonymized_{stamp}.csv", mime="text/csv",
                       on_click=_log_export, args=(user, "anonymized patients CSV"))

    st.markdown("**2. Encrypted recovery backup** (exactly as stored; unreadable without `secret.key`)")
    st.download_button("⬇️ Encrypted patients backup (CSV)", to_csv_bytes(pd.DataFrame(rows)),
                       file_name=f"patients_encrypted_backup_{stamp}.csv", mime="text/csv",
                       on_click=_log_export, args=(user, "encrypted patients backup CSV"))

    st.markdown("**3. Raw identifiable dataset** (restricted; use only when legally required)")
    if st.checkbox("I understand this file contains identifiable personal data and must be "
                   "handled under GDPR Art. 32."):
        auth.require_permission(user, "view_raw")
        st.download_button("⬇️ Raw patients (CSV)", to_csv_bytes(raw_df(rows)),
                           file_name=f"patients_RAW_{stamp}.csv", mime="text/csv",
                           on_click=_log_export, args=(user, "RAW identifiable patients CSV"))

    st.markdown("**4. Full database backup** (consistent SQLite snapshot in `backups/`)")
    if st.button("🗄️ Create database backup", key="backup_btn"):
        try:
            path = db.backup_database()
            audit.log_action(user["user_id"], user["role"], audit.BACKUP, f"Database backup created: {path}")
            st.success(f"Backup created: `{path}`")
        except db.DatabaseError as exc:
            st.error(f"Backup failed: {exc}")
    last = db.get_meta("last_backup")
    st.caption(f"Last backup: {last or 'never'}")


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------
def render(user: dict) -> None:
    auth.require_permission(user, "view_anonymized")
    st.header("🛡️ Admin Dashboard")
    show_flash()

    rows = db.get_patients()
    logs_today = sum(1 for l in audit.get_logs() if l["timestamp"].startswith(f"{datetime.now():%Y-%m-%d}"))
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total patients", len(rows))
    m2.metric("Anonymized", sum(1 for r in rows if r["anonymized_name"]))
    m3.metric("Pending anonymization", sum(1 for r in rows if r["anonymized_name"] is None))
    m4.metric("Log entries today", logs_today)

    expired = len(db.get_expired_patient_ids())
    if expired:
        st.warning(f"🔴 {expired} record(s) have passed their retention date. "
                   "Review them in the **GDPR & Retention** tab.")

    t_rec, t_manage, t_audit, t_analytics, t_gdpr, t_export = st.tabs(
        ["📋 Patient Records", "✏️ Manage Records", "🔍 Integrity Audit Log",
         "📊 Analytics", "🧾 GDPR & Retention", "💾 Backup & Export"])
    with t_rec:
        _records_tab(user, rows)
    with t_manage:
        _manage_tab(user, rows)
    with t_audit:
        _audit_tab(user)
    with t_analytics:
        analytics_view.render(user)
    with t_gdpr:
        gdpr_view.render(user)
    with t_export:
        _export_tab(user, rows)
