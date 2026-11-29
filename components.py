"""
components.py - UI pieces shared across pages:
  * consent_gate()             - user consent banner (BONUS, GDPR Art. 7)
  * footer()                   - uptime / last sync / DB status (Availability, spec 3.iv)
  * rerun_if_session_expired() - keeps auto-refreshing sections from outliving a session
"""

from datetime import datetime, timedelta

import streamlit as st

import audit
import config
import database as db


# ---------------------------------------------------------------------------
# Consent banner
# ---------------------------------------------------------------------------
def consent_gate(user: dict) -> str:
    """Block the dashboard until the user accepts the current privacy notice.

    Returns "accepted" (show the app), "pending" (banner is shown) or "declined"."""
    if st.session_state.get("consent_ok") or db.has_consented(user["user_id"]):
        st.session_state["consent_ok"] = True
        return "accepted"

    _, col, _ = st.columns([1, 2.2, 1])
    with col:
        st.markdown("## 🔐 Privacy notice & consent")
        with st.container(border=True):
            st.markdown(config.PRIVACY_NOTICE)
        c1, c2 = st.columns(2)
        accept = c1.button("✅ I accept", type="primary", width="stretch", key="consent_accept")
        decline = c2.button("❌ Decline and log out", width="stretch", key="consent_decline")

    if accept:
        db.record_consent(user["user_id"])
        audit.log_action(user["user_id"], user["role"], audit.CONSENT,
                         f"Accepted privacy notice v{config.PRIVACY_POLICY_VERSION}")
        st.session_state["consent_ok"] = True
        st.rerun()
    if decline:
        audit.log_action(user["user_id"], user["role"], audit.CONSENT,
                         f"Declined privacy notice v{config.PRIVACY_POLICY_VERSION}")
        return "declined"
    return "pending"


# ---------------------------------------------------------------------------
# Footer
# ---------------------------------------------------------------------------
def _fmt_duration(delta: timedelta) -> str:
    total = int(delta.total_seconds())
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, seconds = divmod(rem, 60)
    return (f"{days}d " if days else "") + f"{hours:02d}h {minutes:02d}m {seconds:02d}s"


def footer(app_started: datetime) -> None:
    """System status bar: DB health, uptime, last sync, last backup."""
    healthy = db.health_check()
    try:
        last_sync = db.get_meta("last_sync", "-")
        last_backup = db.get_meta("last_backup", "never")
    except db.DatabaseError:
        last_sync = last_backup = "unavailable"

    st.divider()
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.caption("🟢 Database online" if healthy else "🔴 Database unavailable")
    c2.caption(f"⏱️ Uptime: {_fmt_duration(datetime.now() - app_started)}")
    c3.caption(f"🔄 Last sync: {last_sync}")
    c4.caption(f"💾 Last backup: {last_backup}")
    c5.caption(f"🕒 Page refreshed: {datetime.now():%H:%M:%S}")


# ---------------------------------------------------------------------------
# Session helper for auto-refreshing fragments
# ---------------------------------------------------------------------------
def rerun_if_session_expired() -> None:
    """Auto-refreshing sections (st.fragment) re-run only themselves, so they
    would keep showing data after the session timed out. If the session is
    stale, trigger a full rerun so app.py logs the user out."""
    last = st.session_state.get("last_activity")
    if last and datetime.now() - last > timedelta(minutes=config.SESSION_TIMEOUT_MINUTES):
        st.rerun(scope="app")
