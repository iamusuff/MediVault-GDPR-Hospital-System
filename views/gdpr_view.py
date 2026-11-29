"""
views/gdpr_view.py - GDPR & Data Retention tab (BONUS), Admin only.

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
from components import rerun_if_session_expired
from views.common import log_view_once
from views.patient_forms import flash

STATUS_LABEL = {"expired": "🔴 Expired", "expiring": "🟠 Expiring soon", "active": "🟢 Active"}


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
    upcoming = sorted((i["seconds_left"], r) for r, i in infos if i["seconds_left"] > 0)

    c1, c2, c3 = st.columns(3)
    c1.metric("🔴 Expired (awaiting purge)", expired)
    c2.metric(f"🟠 Expiring within {config.RETENTION_WARNING_DAYS} days", expiring)
    if upcoming:
        secs, row = upcoming[0]
        who = row["anonymized_name"] or f"#{row['patient_id']}"
        c3.metric(f"⏳ Next expiry ({who})", gdpr.format_countdown(secs))
    else:
        c3.metric("⏳ Next expiry", "-")


def render(user: dict) -> None:
    auth.require_permission(user, "purge_expired")
    st.subheader("🧾 GDPR compliance & data retention")
    log_view_once(user, "admin_gdpr", "Viewed GDPR & retention dashboard")

    # ---- 1. Retention timer ----
    st.markdown("#### ⏳ Data retention timer")
    st.caption("Storage limitation (GDPR Art. 5(1)(e)): personal data is kept no longer than necessary.")
    _live_countdown()

    rows = db.get_patients()
    st.dataframe(
        _retention_rows(rows), hide_index=True,
        column_config={
            "Time remaining": st.column_config.ProgressColumn(
                "Time remaining", help="Share of the retention period still left",
                min_value=0.0, max_value=1.0, format="percent"),
        },
    )

    # ---- 2. Purge ----
    expired_ids = db.get_expired_patient_ids()
    with st.container(border=True):
        st.markdown(f"**🗑️ Purge expired records:** {len(expired_ids)} record(s) past retention.")
        confirm = st.checkbox("I confirm these records are no longer needed and may be permanently deleted.",
                              key="purge_confirm", disabled=not expired_ids)
        if st.button("Purge expired records", type="primary", key="purge_btn",
                     disabled=not (expired_ids and confirm)):
            purged = gdpr.purge_expired(user)
            flash(f"Purged {len(purged)} expired record(s).")
            st.rerun()

    # ---- 3. Retention policy ----
    with st.expander("⚙️ Retention policy for new records"):
        current = gdpr.get_retention_days()
        days = st.number_input("Retention period (days)", min_value=config.MIN_RETENTION_DAYS,
                               max_value=config.MAX_RETENTION_DAYS, value=current, step=30,
                               key="retention_days_input")
        if st.button("Save policy", key="retention_save", disabled=days == current):
            try:
                gdpr.set_retention_days(user, int(days))
                flash(f"Retention period for new records set to {int(days)} days.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))

    st.divider()

    # ---- 4. Subject access request ----
    st.markdown("#### 📦 Subject access request (GDPR Art. 15)")
    st.caption("Export everything held about one patient as JSON. The purpose is recorded in the audit log.")
    if rows:
        labels = {r["patient_id"]: f"#{r['patient_id']} ({r['anonymized_name'] or 'pending'})" for r in rows}
        c1, c2 = st.columns(2)
        pid = c1.selectbox("Patient", list(labels), format_func=labels.get, key="sar_patient")
        purpose = c2.selectbox("Purpose", config.ACCESS_PURPOSES, index=1, key="sar_purpose")
        if st.button("Prepare export", key="sar_prepare"):
            try:
                st.session_state["sar_file"] = (gdpr.subject_access_filename(pid),
                                                gdpr.subject_access_export(user, pid, purpose))
            except ValueError as exc:
                st.error(str(exc))
        if "sar_file" in st.session_state:
            name, data = st.session_state["sar_file"]
            st.download_button("⬇️ Download subject access export (JSON)", data, file_name=name,
                               mime="application/json", key="sar_download",
                               on_click=lambda: st.session_state.pop("sar_file", None))
    st.caption("The right to erasure (Art. 17) is in **Manage Records → Erase a patient record**.")

    st.divider()

    # ---- 5. Consent records ----
    st.markdown("#### ✍️ Staff consent records (GDPR Art. 7(1))")
    consents = db.get_consents()
    if consents:
        st.dataframe(pd.DataFrame(consents), hide_index=True)
    else:
        st.info("No consent records yet.")
