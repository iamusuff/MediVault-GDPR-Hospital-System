"""
auth.py - Authentication and Role-Based Access Control (RBAC).

  * authenticate()       - verifies credentials against salted PBKDF2 hashes,
                           with account lockout after repeated failures
  * has_permission()     - looks up the RBAC permission matrix in config.py
  * require_permission() - server-side guard called before every sensitive
                           action; denied attempts are written to the audit log

This module has no Streamlit code, so it can be unit-tested on its own.
"""

from datetime import datetime, timedelta

import audit
import config
import database as db
import security

GENERIC_FAIL = "Invalid username or password."   # never reveal which part was wrong


class AccessDenied(Exception):
    """Raised when a role tries an action outside its permissions."""


def authenticate(username: str, password: str):
    """Return (user_dict, message). user_dict is None if login failed."""
    username = (username or "").strip()
    if not username or not password:
        return None, "Please enter both username and password."

    user = db.get_user_by_username(username)
    if user is None:
        audit.log_action(None, None, audit.LOGIN_FAILED, f"Unknown username '{username}'")
        return None, GENERIC_FAIL

    # 1) Is the account currently locked?
    now = datetime.now()
    if user["locked_until"]:
        locked_until = datetime.strptime(user["locked_until"], config.TS_FORMAT)
        if now < locked_until:
            mins = max(1, int((locked_until - now).total_seconds() // 60) + 1)
            audit.log_action(user["user_id"], user["role"], audit.LOGIN_BLOCKED,
                             "Login attempt while account locked")
            return None, f"Account locked due to repeated failed logins. Try again in ~{mins} min."

    # 2) Check password
    if not security.verify_password(password, user["salt"], user["password_hash"]):
        attempts = user["failed_attempts"] + 1
        if attempts >= config.MAX_FAILED_ATTEMPTS:
            until = (now + timedelta(minutes=config.LOCKOUT_MINUTES)).strftime(config.TS_FORMAT)
            db.set_login_state(user["user_id"], 0, until)
            audit.log_action(user["user_id"], user["role"], audit.ACCOUNT_LOCKED,
                             f"{attempts} failed attempts - locked until {until}")
            return None, (f"Too many failed attempts. Account locked for "
                          f"{config.LOCKOUT_MINUTES} minutes.")
        db.set_login_state(user["user_id"], attempts, None)
        audit.log_action(user["user_id"], user["role"], audit.LOGIN_FAILED,
                         f"Wrong password (attempt {attempts}/{config.MAX_FAILED_ATTEMPTS})")
        left = config.MAX_FAILED_ATTEMPTS - attempts
        return None, f"{GENERIC_FAIL} {left} attempt(s) left before lockout."

    # 3) Success: reset counters and log it
    db.set_login_state(user["user_id"], 0, None)
    audit.log_action(user["user_id"], user["role"], audit.LOGIN, "Successful login")
    safe_user = {k: user[k] for k in ("user_id", "username", "role")}  # no hash/salt in session
    return safe_user, "Login successful."


def has_permission(role: str, permission: str) -> bool:
    return permission in config.PERMISSIONS.get(role, set())


def require_permission(user: dict, permission: str) -> None:
    """Server-side RBAC check. Logs and raises AccessDenied if not allowed."""
    if not user or not has_permission(user.get("role"), permission):
        audit.log_action(
            user.get("user_id") if user else None,
            user.get("role") if user else None,
            audit.ACCESS_DENIED,
            f"Attempted '{permission}' without permission",
        )
        raise AccessDenied(f"Your role is not allowed to perform '{permission}'.")
