"""
Admin pages: Overview, Patient records (raw/anonymized + Anonymize Data +
single-record decryption), Manage records, Integrity audit log, Backup & export.
(Analytics and GDPR & retention live in their own modules.)
"""

import hashlib
from datetime import datetime

import pandas as pd
import streamlit as st

import audit
import auth
import config
import database as db
import gdpr
import ui
from views.common import (anonymized_df, humanize_action, log_view_once, raw_df, relative_time,
                          to_csv_bytes)
from views.patient_forms import (add_patient_form, delete_patient_form, edit_patient_form,
                                 flash, show_flash)

SECURITY_EVENTS = {audit.LOGIN_FAILED, audit.LOGIN_BLOCKED, audit.ACCOUNT_LOCKED, audit.ACCESS_DENIED, "error"}
SENSITIVE_EVENTS = {audit.DECRYPT, audit.EXPORT, audit.PURGE, audit.DELETE}


# ---------------------------------------------------------------------------
# Callbacks (run BEFORE the page re-renders, so numbers are always fresh)
# ---------------------------------------------------------------------------
def _anonymize(user: dict) -> None:
    try:
        auth.require_permission(user, "anonymize")
        total = len(db.get_patients())
        newly = db.anonymize_all()
        audit.log_action(user["user_id"], user["role"], audit.ANONYMIZE,
                         f"Anonymized {newly} new record(s); refreshed masks on {total} record(s)")
        flash(f"Anonymization complete: {newly} new record(s) pseudonymized, {total} refreshed.")
    except (auth.AccessDenied, db.DatabaseError) as exc:
        flash(f"Anonymization failed: {exc}", "error")


def _log_export(user: dict, what: str) -> None:
    audit.log_action(user["user_id"], user["role"], audit.EXPORT, f"Downloaded {what}")


def _event_status(action: str, details: str) -> str:
    if action in SECURITY_EVENTS:
        return "fail"
    if action in SENSITIVE_EVENTS or "RAW" in (details or ""):
        return "warn"
    return "ok"


# ---------------------------------------------------------------------------
# Overview
# ---------------------------------------------------------------------------
def overview(user: dict) -> None:
    auth.require_permission(user, "view_anonymized")
    ui.page_header("Overview", "Protection status, integrity and recent activity across the hospital records.")
    show_flash()
    log_view_once(user, "admin_overview", "Viewed admin overview")

    rows = db.get_patients()
    logs = audit.get_logs()
    today = f"{datetime.now():%Y-%m-%d}"
    today_logs = [l for l in logs if l["timestamp"].startswith(today)]
    pending = sum(1 for r in rows if r["anonymized_name"] is None)
    expired = len(db.get_expired_patient_ids())
    expiring = sum(1 for r in rows if gdpr.retention_info(r["retention_until"])["status"] == "expiring")
    security_today = sum(1 for l in today_logs if l["action"] in SECURITY_EVENTS)

    if expired:
        ui.banner("warn", f"{expired} record(s) are past their retention date.",
                  "Under GDPR storage limitation they should be reviewed and purged in GDPR & retention.")

    ui.kpi_strip([
        {"label": "Patients", "value": len(rows), "note": f"{len(rows) - pending} pseudonymized"},
        {"label": "Awaiting anonymization", "value": pending, "flag": pending > 0,
         "note": "Run Anonymize Data" if pending else "All records masked", "tone": "warn" if pending else ""},
        {"label": "Audit entries today", "value": len(today_logs), "note": f"{len(logs)} in total"},
        {"label": "Security events today", "value": security_today, "flag": security_today > 0,
         "note": "Failed or denied attempts", "tone": "fail" if security_today else ""},
    ])

    ok, total, bad_id, _ = audit.verify_chain()
    last_backup = db.get_meta("last_backup")
    consents = db.get_consents()
    retention_days = gdpr.get_retention_days()
    ui.section("Protection status", "Each safeguard behind the data, and whether it is healthy right now.")
    ui.status_tiles([
        {"name": "Audit log integrity", "status": "ok" if ok else "fail", "label": "Verified" if ok else "Tampered",
         "sub": f"{total} entries, hash chain intact" if ok else f"Chain breaks at entry #{bad_id}",
         "sub_tone": "" if ok else "fail"},
        {"name": "Encryption at rest", "status": "ok", "label": "Active",
         "sub": "Name, contact and diagnosis (Fernet)"},
        {"name": "Anonymization", "status": "warn" if pending else "ok",
         "label": f"{pending} pending" if pending else "Complete",
         "sub": "Legacy records not yet masked" if pending else "Every record pseudonymized",
         "sub_tone": "warn" if pending else ""},
        {"name": "Data retention", "status": "fail" if expired else ("warn" if expiring else "ok"),
         "label": f"{expired} expired" if expired else (f"{expiring} expiring" if expiring else "Within policy"),
         "sub": f"Policy: {retention_days} days for new records"},
        {"name": "Backups", "status": "ok" if last_backup else "warn",
         "label": "Backed up" if last_backup else "None yet",
         "sub": f"Last backup {last_backup}" if last_backup else "Create one in Backup & export",
         "sub_tone": "" if last_backup else "warn"},
        {"name": "Staff consent", "status": "ok", "label": f"{len(consents)} accepted",
         "sub": f"Privacy notice v{config.PRIVACY_POLICY_VERSION}"},
    ])

    with ui.card("activity"):
        ui.card_header("Recent activity", "The latest entries in the tamper-evident audit log.")
        now = datetime.now()
        ui.activity_list([{
            "status": _event_status(l["action"], l["details"]),
            "title": humanize_action(l["action"]),
            "sub": f"{l['username'] or 'System'} · {l['details'] or ''}",
            "right": relative_time(l["timestamp"], now),
        } for l in logs[:8]])


# ---------------------------------------------------------------------------
# Patient records
# ---------------------------------------------------------------------------
def records(user: dict) -> None:
    auth.require_permission(user, "view_anonymized")
    ui.page_header("Patient records",
                   "Pseudonymized by default. Identifiable data is revealed only for a stated purpose, and every access is logged.")
    show_flash()
    rows = db.get_patients()
    pending = sum(1 for r in rows if r["anonymized_name"] is None)

    c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
    mode = c1.segmented_control("View", ["Anonymized", "Raw (decrypted)"], default="Anonymized",
                                required=True, key="view_mode", label_visibility="collapsed")
    c2.button("Anonymize Data", type="primary", on_click=_anonymize,
              args=(user,), width="stretch", key="anonymize_btn",
              help="Pseudonymize names (ANON_xxxx), mask contacts (XXX-XXX-1234) and generalize "
                   "diagnoses to categories. Originals stay encrypted with Fernet.")
    if pending:
        ui.banner("info", f"{pending} migrated record(s) are not anonymized yet.",
                  "Doctors cannot see them until you run Anonymize Data.")

    if mode == "Raw (decrypted)":
        auth.require_permission(user, "view_raw")
        purpose = st.selectbox("Purpose of access (required, recorded in the audit log)",
                               config.ACCESS_PURPOSES, index=None, placeholder="Select a purpose...",
                               key="raw_purpose")
        if purpose is None:
            ui.banner("info", "State why you need identifiable data.",
                      "Decrypted names, contacts and diagnoses are shown only after a purpose is chosen.")
            return
        log_view_once(user, f"admin_raw:{purpose}",
                      f"Viewed RAW decrypted patient data ({len(rows)} records) - purpose: {purpose}")
        ui.banner("warn", "Identifiable personal data is visible.",
                  f"Purpose recorded: {purpose}. Do not copy or share outside that purpose.")
        with ui.card("raw"):
            ui.card_header("Decrypted records", f"{len(rows)} records · decrypted in memory, never stored in plain text")
            st.dataframe(raw_df(rows), hide_index=True)
    else:
        log_view_once(user, "admin_anon", f"Viewed anonymized patient data ({len(rows)} records)")
        with ui.card("anon"):
            ui.card_header("Anonymized records", f"{len(rows)} records · name pseudonymized, contact masked, diagnosis generalized")
            st.dataframe(anonymized_df(rows, only_anonymized=False), hide_index=True)
        _decrypt_one(user, rows)


def _decrypt_one(user: dict, rows: list) -> None:
    """BONUS: reversible anonymization. Re-identify ONE record with Fernet,
    only after stating a purpose. The result is shown once (not kept in session)."""
    if not rows:
        return
    with ui.card("decrypt"):
        ui.card_header("Reveal a single record",
                       "Fernet decryption of one pseudonymized record, for a stated purpose. Shown once and logged.",
                       ui.badge("neutral", "Reversible"))
        labels = {r["patient_id"]: r["anonymized_name"] or f"#{r['patient_id']} (pending)" for r in rows}
        c1, c2, c3 = st.columns([1.2, 2, 1], vertical_alignment="bottom")
        pid = c1.selectbox("Record", list(labels), format_func=labels.get, key="decrypt_id")
        purpose = c2.selectbox("Purpose", config.ACCESS_PURPOSES, index=None,
                               placeholder="Select a purpose...", key="decrypt_purpose")
        clicked = c3.button("Decrypt", key="decrypt_btn",
                            disabled=purpose is None, width="stretch")
        if clicked:
            try:
                rec = gdpr.decrypt_record(user, pid, purpose)
                st.success(f"**{rec['pseudonym'] or '#' + str(rec['patient_id'])}** → "
                           f"**{rec['name']}** · {rec['contact']} · {rec['diagnosis']}")
                st.caption("Shown once for this request. The decryption and its purpose were logged.")
            except ValueError as exc:
                st.error(str(exc))


# ---------------------------------------------------------------------------
# Manage records
# ---------------------------------------------------------------------------
def manage(user: dict) -> None:
    auth.require_permission(user, "edit_patient")
    ui.page_header("Manage records", "Register, correct or erase patient records. Every change is validated, encrypted and logged.")
    show_flash()
    rows = db.get_patients()
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        add_patient_form(user)
    with c2:
        edit_patient_form(user, [r["patient_id"] for r in rows])
    st.write("")
    delete_patient_form(user, rows)


# ---------------------------------------------------------------------------
# Integrity audit log
# ---------------------------------------------------------------------------
def audit_log(user: dict) -> None:
    auth.require_permission(user, "view_audit_log")
    logs = audit.get_logs()
    ok, total, bad_id, reason = audit.verify_chain()
    ui.page_header("Integrity Audit Log",
                   "Who did what, when and why. Append-only (database triggers) and hash-chained (SHA-256).",
                   ui.badge("ok", "Chain intact") if ok else ui.badge("fail", f"Tampered at #{bad_id}"))
    log_view_once(user, "admin_audit", f"Viewed integrity audit log ({len(logs)} entries)")

    with ui.card("verify"):
        c1, c2 = st.columns([3, 1], vertical_alignment="center")
        with c1:
            ui.card_header("Integrity verification",
                           "Recomputes every hash in order. Any edited, removed or reordered entry breaks the chain.")
        clicked = c2.button("Verify now", key="verify_btn", width="stretch")
        if clicked:
            auth.require_permission(user, "verify_audit_log")
            ok, total, bad_id, reason = audit.verify_chain()
            audit.log_action(user["user_id"], user["role"], audit.VERIFY_LOG,
                             f"Chain verification: {'PASS' if ok else 'FAIL at #' + str(bad_id)} ({total} entries)")
            if ok:
                st.success(f"Log intact: all {total} entries verified. {reason}.")
            else:
                st.error(f"Tampering detected at log #{bad_id}: {reason}.")

    if not logs:
        st.info("No log entries yet.")
        return
    df = pd.DataFrame(logs)
    df["username"] = df["username"].fillna("(unknown/system)")
    df["role"] = df["role"].fillna("-")
    df["date"] = pd.to_datetime(df["timestamp"]).dt.date

    with ui.card("logtable"):
        f1, f2, f3 = st.columns(3)
        users = f1.multiselect("User", sorted(df["username"].unique()), placeholder="All users")
        actions = f2.multiselect("Action", sorted(df["action"].unique()), placeholder="All actions")
        date_range = f3.date_input("Date range", value=(df["date"].min(), df["date"].max()))
        if users:
            df = df[df["username"].isin(users)]
        if actions:
            df = df[df["action"].isin(actions)]
        if isinstance(date_range, (list, tuple)) and len(date_range) == 2:
            df = df[(df["date"] >= date_range[0]) & (df["date"] <= date_range[1])]

        show_hash = st.toggle("Show hash-chain columns", key="show_hash")
        cols = ["log_id", "timestamp", "username", "role", "action", "details"]
        if show_hash:
            cols += ["prev_hash", "row_hash"]
        st.dataframe(df[cols], hide_index=True, height=min(460, 38 + 35 * max(len(df), 1)),
                     column_config={
                         "log_id": st.column_config.NumberColumn("Entry", format="#%d", width="small"),
                         "timestamp": "Time", "username": "User", "role": "Role",
                         "action": "Action", "details": st.column_config.TextColumn("Details", width="large"),
                         "prev_hash": "Previous hash", "row_hash": "Entry hash",
                     })

        c1, c2 = st.columns([3, 1], vertical_alignment="center")
        c1.caption(f"Showing {len(df)} of {len(logs)} entries.")
        # Exports always include the hashes so the chain can be re-verified offline.
        export_cols = ["log_id", "timestamp", "username", "role", "action", "details", "prev_hash", "row_hash"]
        data = to_csv_bytes(df[export_cols])
        checksum = hashlib.sha256(data).hexdigest()
        c2.download_button("Export CSV", data,
                           file_name=f"audit_log_{datetime.now():%Y%m%d_%H%M%S}.csv", mime="text/csv",
                           on_click=_log_export,
                           args=(user, f"audit log CSV ({len(df)} entries, SHA-256 {checksum[:16]}...)"),
                           width="stretch", key="log_export")
        st.caption(f"Secure export: Admin only, logged, includes the hash chain for offline re-verification. "
                   f"File SHA-256: `{checksum}`")


# ---------------------------------------------------------------------------
# Backup & export
# ---------------------------------------------------------------------------
def export(user: dict) -> None:
    auth.require_permission(user, "export_data")
    ui.page_header("Backup & export", "Recovery copies and data exports. Every download and backup is recorded in the audit log.")
    log_view_once(user, "admin_export", "Viewed backup & export page")
    rows = db.get_patients()
    stamp = f"{datetime.now():%Y%m%d_%H%M%S}"

    c1, c2 = st.columns(2, gap="medium")
    with c1, ui.card("exp_backup"):
        last = db.get_meta("last_backup")
        ui.card_header("Database backup", "Consistent SQLite snapshot (online backup API) saved to backups/.",
                       ui.badge("ok", "Backed up") if last else ui.badge("warn", "None yet"))
        if st.button("Create backup", type="primary", key="backup_btn"):
            try:
                path = db.backup_database()
                audit.log_action(user["user_id"], user["role"], audit.BACKUP, f"Database backup created: {path}")
                st.success(f"Backup created: `{path}`")
            except db.DatabaseError as exc:
                st.error(f"Backup failed: {exc}")
        st.caption(f"Last backup: {db.get_meta('last_backup') or 'never'}")
    with c2, ui.card("exp_enc"):
        ui.card_header("Encrypted recovery copy", "Patient table exactly as stored. Unreadable without secret.key.",
                       ui.badge("neutral", "Encrypted"))
        st.download_button("Download CSV", to_csv_bytes(pd.DataFrame(rows)),
                           file_name=f"patients_encrypted_backup_{stamp}.csv", mime="text/csv",
                           on_click=_log_export, args=(user, "encrypted patients backup CSV"), key="exp_enc_dl")

    c3, c4 = st.columns(2, gap="medium")
    with c3, ui.card("exp_anon"):
        ui.card_header("Anonymized dataset", "Pseudonyms, masked contacts and diagnoses. Safe to share for analysis.",
                       ui.badge("ok", "No identities"))
        st.download_button("Download CSV", to_csv_bytes(anonymized_df(rows, False)),
                           file_name=f"patients_anonymized_{stamp}.csv", mime="text/csv",
                           on_click=_log_export, args=(user, "anonymized patients CSV"), key="exp_anon_dl")
    with c4, ui.card("exp_raw"):
        ui.card_header("Identifiable dataset", "Decrypted names and contacts. Only when legally required.",
                       ui.badge("warn", "Restricted"))
        if st.checkbox("I understand this file contains identifiable personal data and must be handled "
                       "under GDPR Art. 32.", key="raw_ack"):
            auth.require_permission(user, "view_raw")
            st.download_button("Download CSV", to_csv_bytes(raw_df(rows)),
                               file_name=f"patients_RAW_{stamp}.csv", mime="text/csv",
                               on_click=_log_export, args=(user, "RAW identifiable patients CSV"), key="exp_raw_dl")
