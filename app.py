"""
app.py - MediVault entry point (run with:  streamlit run app.py)

Flow:  bootstrap DB  ->  login page  ->  (session timeout check)  ->
       role-based dashboard (RBAC)   ->  logout
"""

import sys
from datetime import datetime, timedelta

import streamlit as st

import audit
import auth
import components
import config
import database as db
from views import admin_view, doctor_view, receptionist_view

st.set_page_config(page_title=f"{config.APP_NAME} | Hospital", page_icon="🏥", layout="wide")

# Each role is routed to exactly one dashboard (RBAC at the routing level).
ROLE_VIEWS = {
    config.ROLE_ADMIN: admin_view.render,
    config.ROLE_DOCTOR: doctor_view.render,
    config.ROLE_RECEPTIONIST: receptionist_view.render,
}
ROLE_BADGES = {
    config.ROLE_ADMIN: "🛡️ Admin",
    config.ROLE_DOCTOR: "🩺 Doctor",
    config.ROLE_RECEPTIONIST: "🗂️ Receptionist",
}


# ---------------------------------------------------------------------------
# Startup (runs once per server process)
# ---------------------------------------------------------------------------
@st.cache_resource
def bootstrap() -> datetime:
    """Create/seed the database and remember when the system started (uptime)."""
    # If the database exists but the encryption key is gone, a new key would make
    # every record unreadable, so refuse to start instead of silently generating one.
    if config.DB_PATH.exists() and not config.KEY_PATH.exists():
        raise db.DatabaseError(
            "Encryption key 'secret.key' is missing. Restore it from backup. "
            "Without it the encrypted patient data cannot be read.")
    if db.init_db():
        audit.log_action(None, "system", audit.SYSTEM_INIT, "Database created and seeded")
    return datetime.now()


# ---------------------------------------------------------------------------
# Session helpers
# ---------------------------------------------------------------------------
def current_user():
    return st.session_state.get("user")


def logout(action: str = audit.LOGOUT, details: str = "User logged out", flash: str = None) -> None:
    user = current_user()
    if user:
        audit.log_action(user["user_id"], user["role"], action, details)
    # Wipe the whole session (user, view-log markers, searches, messages ...)
    st.session_state.clear()
    if flash:
        st.session_state["flash"] = flash


def enforce_session_timeout() -> None:
    """Auto-logout after SESSION_TIMEOUT_MINUTES of inactivity."""
    last = st.session_state.get("last_activity")
    if current_user() and last:
        if datetime.now() - last > timedelta(minutes=config.SESSION_TIMEOUT_MINUTES):
            logout(audit.SESSION_TIMEOUT,
                   f"Auto-logout after {config.SESSION_TIMEOUT_MINUTES} min inactivity",
                   flash="Your session expired due to inactivity. Please log in again.")
            return
    st.session_state["last_activity"] = datetime.now()


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------
def login_page() -> None:
    _, col, _ = st.columns([1, 1.2, 1])
    with col:
        st.markdown(f"<h1 style='text-align:center'>🏥 {config.APP_NAME}</h1>", unsafe_allow_html=True)
        st.markdown(f"<p style='text-align:center;color:gray'>{config.APP_TAGLINE}</p>",
                    unsafe_allow_html=True)

        flash = st.session_state.pop("flash", None)
        if flash:
            st.info(flash)

        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Log in", type="primary", width="stretch")

        if submitted:
            try:
                user, message = auth.authenticate(username, password)
            except db.DatabaseError as exc:
                st.error(f"Login is temporarily unavailable. {exc}")
                return
            if user:
                st.session_state["user"] = user
                st.session_state["last_activity"] = datetime.now()
                st.rerun()
            else:
                st.error(message)

        st.caption("🔒 Passwords are stored as salted PBKDF2-SHA256 hashes. "
                   f"Accounts lock after {config.MAX_FAILED_ATTEMPTS} failed attempts.")


def sidebar(user: dict) -> None:
    with st.sidebar:
        st.markdown(f"## 🏥 {config.APP_NAME}")
        st.markdown(f"**User:** {user['username']}")
        st.markdown(f"**Role:** {ROLE_BADGES.get(user['role'], user['role'])}")
        if st.session_state.get("consent_ok"):
            st.caption(f"✅ Privacy notice v{config.PRIVACY_POLICY_VERSION} accepted")
        st.caption(f"⏲️ Auto-logout after {config.SESSION_TIMEOUT_MINUTES} min of inactivity")
        st.divider()
        if st.button("🚪 Log out", width="stretch"):
            logout(flash="You have been logged out.")
            st.rerun()


def dashboard(user: dict) -> None:
    # GDPR consent banner: the dashboard stays blocked until the notice is accepted.
    status = components.consent_gate(user)
    if status == "declined":
        logout(details="Logged out after declining privacy notice",
               flash="You must accept the privacy notice to use the system.")
        st.rerun()
    if status == "pending":
        return

    sidebar(user)
    render = ROLE_VIEWS.get(user["role"])
    if render is None:  # unknown role -> deny everything
        st.error("Your account has no valid role. Contact the administrator.")
        return
    try:
        render(user)
    except auth.AccessDenied as exc:
        st.error(f"⛔ Access denied: {exc}")
    except db.DatabaseError as exc:
        st.error(f"⚠️ A database error occurred, please try again. ({exc})")
    except Exception as exc:  # last resort: never show a crash page (availability)
        print(f"[app] unexpected error: {exc!r}", file=sys.stderr)
        st.error("⚠️ An unexpected error occurred. The incident was recorded; please retry.")
        audit.log_action(user["user_id"], user["role"], "error", f"Unexpected error: {type(exc).__name__}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    try:
        st.session_state["app_started"] = bootstrap()
    except db.DatabaseError as exc:
        st.error(f"⚠️ The system could not start: {exc}")
        st.stop()

    enforce_session_timeout()
    user = current_user()
    if user is None:
        login_page()
    else:
        dashboard(user)
    components.footer(st.session_state.get("app_started") or bootstrap())


main()
