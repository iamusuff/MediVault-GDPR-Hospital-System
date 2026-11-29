"""
app.py - MediVault entry point (run with:  streamlit run app.py)

Flow:  bootstrap DB  ->  login page  ->  (session timeout check)  ->
       consent banner  ->  role-based pages (RBAC)  ->  logout
"""

import sys
from datetime import datetime, timedelta

import streamlit as st

import audit
import auth
import components
import config
import database as db
import ui
from views import admin_view, analytics_view, doctor_view, gdpr_view, receptionist_view

st.set_page_config(page_title=f"{config.APP_NAME} | Hospital", page_icon=ui.logo_mark(64),
                   layout="wide", initial_sidebar_state="expanded")

ROLE_LABELS = {
    config.ROLE_ADMIN: "Administrator",
    config.ROLE_DOCTOR: "Doctor",
    config.ROLE_RECEPTIONIST: "Receptionist",
}

# RBAC at the navigation level: each role sees ONLY its own pages.
# (name, Phosphor icon, page function). Every page also re-checks permissions server-side.
NAV = {
    config.ROLE_ADMIN: [
        ("Overview", "squares-four", admin_view.overview),
        ("Patient records", "folder-user", admin_view.records),
        ("Manage records", "note-pencil", admin_view.manage),
        ("Integrity Audit Log", "shield-check", admin_view.audit_log),
        ("Analytics", "chart-line-up", analytics_view.render),
        ("GDPR & retention", "scales", gdpr_view.render),
        ("Backup & export", "cloud-arrow-down", admin_view.export),
    ],
    config.ROLE_DOCTOR: [
        ("Patient records", "folder-user", doctor_view.render),
    ],
    config.ROLE_RECEPTIONIST: [
        ("Register patient", "user-plus", receptionist_view.register),
        ("Update record", "pencil-simple-line", receptionist_view.update),
        ("Registered records", "list-bullets", receptionist_view.records),
    ],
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
    _, col, _ = st.columns([1, 1.05, 1])
    with col:
        ui.login_hero()
        flash = st.session_state.pop("flash", None)
        if flash:
            ui.banner("info", flash)

        with st.form("login_form"):
            username = st.text_input("Username", placeholder="e.g. Dr. Ali")
            password = st.text_input("Password", type="password", placeholder="Password")
            submitted = st.form_submit_button("Sign in", type="primary", width="stretch")

        if submitted:
            try:
                user, message = auth.authenticate(username, password)
            except db.DatabaseError as exc:
                st.error(f"Sign-in is temporarily unavailable. {exc}")
                return
            if user:
                st.session_state["user"] = user
                st.session_state["last_activity"] = datetime.now()
                st.rerun()
            else:
                st.error(message)

        ui.trust_row(["Salted PBKDF2 password hashes",
                      f"Locks after {config.MAX_FAILED_ATTEMPTS} failed attempts",
                      "Every action audited"])


def sidebar(user: dict) -> str:
    """Brand, role-specific navigation, user card. Returns the selected page name."""
    pages = NAV[user["role"]]
    with st.sidebar:
        ui.sidebar_brand()
        st.html('<p class="mv-navhead">' + ROLE_LABELS[user["role"]] + "</p>")
        page = st.radio("Navigation", [name for name, _, _ in pages], key="nav", label_visibility="collapsed")
        ui.nav_icons([ico for _, ico, _ in pages])
        ui.sidebar_user(user["username"], ROLE_LABELS[user["role"]])
        if st.session_state.get("consent_ok"):
            ui.sidebar_meta(f"Privacy notice v{config.PRIVACY_POLICY_VERSION} accepted", "ok")
        ui.sidebar_meta(f"Auto sign-out after {config.SESSION_TIMEOUT_MINUTES} min idle", "clock")
        st.write("")
        if st.button("Sign out", width="stretch", key="logout_btn"):
            logout(flash="You have been signed out.")
            st.rerun()
    return page


def dashboard(user: dict) -> None:
    # GDPR consent banner: the dashboard stays blocked until the notice is accepted.
    status = components.consent_gate(user)
    if status == "declined":
        logout(details="Logged out after declining privacy notice",
               flash="You must accept the privacy notice to use the system.")
        st.rerun()
    if status == "pending":
        return

    pages = NAV.get(user["role"])
    if not pages:  # unknown role -> deny everything
        st.error("Your account has no valid role. Contact the administrator.")
        return
    selected = sidebar(user)
    render = dict((name, fn) for name, _, fn in pages)[selected]
    try:
        render(user)
    except auth.AccessDenied as exc:
        st.error(f"Access denied: {exc}")
    except db.DatabaseError as exc:
        st.error(f"A database error occurred, please try again. ({exc})")
    except Exception as exc:  # last resort: never show a crash page (availability)
        print(f"[app] unexpected error: {exc!r}", file=sys.stderr)
        st.error("An unexpected error occurred. The incident was recorded; please retry.")
        audit.log_action(user["user_id"], user["role"], "error", f"Unexpected error: {type(exc).__name__}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    ui.inject_css()
    try:
        st.session_state["app_started"] = bootstrap()
    except db.DatabaseError as exc:
        st.error(f"The system could not start: {exc}")
        st.stop()

    enforce_session_timeout()
    user = current_user()
    if user is None:
        login_page()
    else:
        dashboard(user)
    components.footer(st.session_state.get("app_started") or bootstrap())


main()
