"""
views/gdpr_view.py - GDPR & Data Retention page (BONUS), Admin only.

  * Live retention countdown (ticks every second) + per-record retention timers
  * Purge expired records (storage limitation)
  * Retention policy setting for new records
  * Subject access request export (Art. 15)
  * Staff consent records (Art. 7(1))
"""

import pandas as pd
import streamlit as st

import auth
import config
import database as db
import gdpr
import ui
from components import rerun_if_session_expired
from views.common import log_view_once
from views.patient_forms import flash, show_flash

STATUS_LABEL = {"expired": "Expired", "expiring": "Expiring soon", "active": "Active"}
STATUS_TONE = {"Expired": "fail", "Expiring soon": "warn", "Active": "ok"}   # word + colour, never colour alone


def _retention_rows(rows: list) -> pd.DataFrame:
    data = []
    for r in rows:
        info = gdpr.retention_info(r["retention_until"])
        data.append({
            "Patient": r["anonymized_name"] or f"#{r['patient_id']} (pending)",
            "Date added": r["date_added"],
            "Retention until": r["retention_until"],
            "Days left": round(info["days_left"], 1),
            "Time remaining": max(0.0, min(1.0, info["days_left"] / config.DEFAULT_RETENTION_DAYS)),
            "Status": STATUS_LABEL[info["status"]],
        })
    return pd.DataFrame(data)


@st.fragment(run_every=1)
def _live_countdown() -> None:
    """The 'data retention timer': ticks every second."""
    rerun_if_session_expired()
    rows = db.get_patients()
    infos = [(r, gdpr.retention_info(r["retention_until"])) for r in rows]
    expired = sum(1 for _, i in infos if i["status"] == "expired")
    expiring = sum(1 for _, i in infos if i["status"] == "expiring")
    upcoming = sorted(((i["seconds_left"], r) for r, i in infos if i["seconds_left"] > 0), key=lambda x: x[0])
    if upcoming:
        secs, row = upcoming[0]
        nxt = {"label": f"Next expiry · {row['anonymized_name'] or '#' + str(row['patient_id'])}",
               "value": gdpr.format_countdown(secs), "note": f"on {row['retention_until']}"}
    else:
        nxt = {"label": "Next expiry", "value": "-"}
    ui.kpi_strip([
        {"label": "Expired, awaiting purge", "value": expired, "flag": expired > 0,
         "note": "Past retention date" if expired else "None", "tone": "fail" if expired else ""},
        {"label": f"Expiring within {config.RETENTION_WARNING_DAYS} days", "value": expiring,
         "note": "Review soon" if expiring else "None", "tone": "warn" if expiring else ""},
        nxt,
    ])


def render(user: dict) -> None:
    auth.require_permission(user, "purge_expired")
    ui.page_header("GDPR & retention",
                   "Storage limitation, data-subject rights and consent records, in one place.",
                   ui.badge("run", "Live timer"))
    show_flash()
    log_view_once(user, "admin_gdpr", "Viewed GDPR & retention dashboard")

    # ---- 1. Retention timer ----
    _live_countdown()
    rows = db.get_patients()
    expired_ids = db.get_expired_patient_ids()
    if expired_ids:
        ui.banner("warn", f"{len(expired_ids)} record(s) have passed their retention date.",
                  "GDPR Art. 5(1)(e): personal data must not be kept longer than necessary. Purge them below.")

    with ui.card("retention"):
        ui.card_header("Retention timers",
                       f"Each record is kept for its retention period ({gdpr.get_retention_days()} days for new records), then purged.")
        t = ui.tokens()
        styled = _retention_rows(rows).style.map(
            lambda v: f"color: {t[STATUS_TONE[v]]}; font-weight: 600", subset=["Status"]).format({"Days left": "{:.1f}"})
        st.dataframe(
            styled, hide_index=True,
            column_config={
                "Time remaining": st.column_config.ProgressColumn(
                    "Time remaining", help="Share of the retention period still left",
                    min_value=0.0, max_value=1.0, format="percent"),
            },
        )

    c1, c2 = st.columns(2, gap="medium")
    # ---- 2. Purge ----
    with c1, ui.card("purge"):
        ui.card_header("Purge expired records", "Permanent deletion of every record past its retention date.",
                       ui.badge("fail", f"{len(expired_ids)} expired") if expired_ids else ui.badge("ok", "Nothing to purge"))
        confirm = st.checkbox("I confirm these records are no longer needed and may be permanently deleted.",
                              key="purge_confirm", disabled=not expired_ids)
        if st.button("Purge expired records", type="primary", key="purge_btn",
                     disabled=not (expired_ids and confirm)):
            purged = gdpr.purge_expired(user)
            flash(f"Purged {len(purged)} expired record(s).")
            st.rerun()

    # ---- 3. Retention policy ----
    with c2, ui.card("policy"):
        ui.card_header("Retention policy", "How long new records are kept. Existing records keep their date.")
        current = gdpr.get_retention_days()
        p1, p2 = st.columns([2, 1], vertical_alignment="bottom")
        days = p1.number_input("Retention period (days)", min_value=config.MIN_RETENTION_DAYS,
                               max_value=config.MAX_RETENTION_DAYS, value=current, step=30,
                               key="retention_days_input")
        if p2.button("Save", key="retention_save", disabled=days == current, width="stretch"):
            try:
                gdpr.set_retention_days(user, int(days))
                flash(f"Retention period for new records set to {int(days)} days.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))

    # ---- 4. Subject access request ----
    with ui.card("sar"):
        ui.card_header("Subject access request",
                       "GDPR Art. 15: export everything held about one patient as JSON. The purpose is logged.",
                       ui.badge("neutral", "Art. 15"))
        if rows:
            labels = {r["patient_id"]: f"#{r['patient_id']} · {r['anonymized_name'] or 'pending'}" for r in rows}
            s1, s2, s3 = st.columns([1.2, 2, 1], vertical_alignment="bottom")
            pid = s1.selectbox("Patient", list(labels), format_func=labels.get, key="sar_patient")
            purpose = s2.selectbox("Purpose", config.ACCESS_PURPOSES, index=1, key="sar_purpose")
            if s3.button("Prepare export", key="sar_prepare", width="stretch"):
                try:
                    st.session_state["sar_file"] = (gdpr.subject_access_filename(pid),
                                                    gdpr.subject_access_export(user, pid, purpose))
                except ValueError as exc:
                    st.error(str(exc))
            if "sar_file" in st.session_state:
                name, data = st.session_state["sar_file"]
                st.download_button("Download export (JSON)", data, file_name=name,
                                   mime="application/json", key="sar_download", type="primary",
                                   on_click=lambda: st.session_state.pop("sar_file", None))
        st.caption("The right to erasure (Art. 17) is under Manage records → Erase a patient record.")

    # ---- 5. Consent records ----
    with ui.card("consents"):
        ui.card_header("Staff consent records", "GDPR Art. 7(1): who accepted which privacy notice, and when.")
        consents = db.get_consents()
        if consents:
            st.dataframe(pd.DataFrame(consents), hide_index=True)
        else:
            st.info("No consent records yet.")
