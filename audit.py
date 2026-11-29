"""
audit.py - Integrity & accountability: the tamper-evident audit log.

Every user action is appended to the `logs` table with the user, role,
action type, timestamp and details (who accessed what, and why).

Two layers of protection:
  1. SQLite triggers (database.py) reject any UPDATE or DELETE on `logs`.
  2. A SHA-256 hash chain: each row stores the hash of the previous row, so if
     anyone edits/deletes a row directly in the file (bypassing the triggers),
     verify_chain() detects exactly where the chain breaks.
"""

import sys

import database as db
import security

GENESIS_HASH = "0" * 64   # prev_hash of the very first log entry

# Action types (kept as constants so logs are consistent and filterable)
LOGIN = "login"
LOGIN_FAILED = "login_failed"
LOGIN_BLOCKED = "login_blocked"
ACCOUNT_LOCKED = "account_locked"
LOGOUT = "logout"
SESSION_TIMEOUT = "session_timeout"
ACCESS_DENIED = "access_denied"
VIEW = "view"
ADD = "add"
UPDATE = "update"
DELETE = "delete"
ANONYMIZE = "anonymize"
DECRYPT = "decrypt"
EXPORT = "export"
BACKUP = "backup"
PURGE = "purge"
CONSENT = "consent"
VERIFY_LOG = "verify_log"
SYSTEM_INIT = "system_init"


def _compute_hash(prev_hash, user_id, role, action, timestamp, details) -> str:
    payload = "|".join([prev_hash, str(user_id), str(role), action, timestamp, details or ""])
    return security.sha256_hex(payload)


def log_action(user_id, role, action: str, details: str = "") -> bool:
    """Append one entry to the hash-chained audit log.

    Returns False (instead of raising) if logging fails, so a logging problem
    never takes the whole dashboard down (availability)."""
    try:
        with db.db_cursor() as conn:
            # BEGIN IMMEDIATE locks the DB for writing, so two sessions cannot
            # read the same "last hash" and fork the chain.
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT row_hash FROM logs ORDER BY log_id DESC LIMIT 1").fetchone()
            prev_hash = row["row_hash"] if row else GENESIS_HASH
            ts = db.now_str()
            row_hash = _compute_hash(prev_hash, user_id, role, action, ts, details)
            conn.execute(
                "INSERT INTO logs(user_id, role, action, timestamp, details, prev_hash, row_hash) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (user_id, role, action, ts, details, prev_hash, row_hash),
            )
        return True
    except db.DatabaseError as exc:
        print(f"[audit] failed to write log entry: {exc}", file=sys.stderr)
        return False


def get_logs() -> list:
    """All log entries (newest first) with the username joined in."""
    with db.db_cursor() as conn:
        rows = conn.execute(
            "SELECT l.log_id, l.user_id, u.username, l.role, l.action, l.timestamp, "
            "l.details, l.prev_hash, l.row_hash "
            "FROM logs l LEFT JOIN users u ON u.user_id = l.user_id "
            "ORDER BY l.log_id DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def verify_chain():
    """Recompute every hash in order.

    Returns (is_valid, total_entries, first_bad_log_id_or_None, reason)."""
    with db.db_cursor() as conn:
        rows = conn.execute("SELECT * FROM logs ORDER BY log_id ASC").fetchall()
    expected_prev = GENESIS_HASH
    for r in rows:
        if r["prev_hash"] != expected_prev:
            return False, len(rows), r["log_id"], "Chain link broken (an entry was removed or reordered)"
        recomputed = _compute_hash(r["prev_hash"], r["user_id"], r["role"], r["action"],
                                   r["timestamp"], r["details"])
        if recomputed != r["row_hash"]:
            return False, len(rows), r["log_id"], "Entry contents were modified"
        expected_prev = r["row_hash"]
    return True, len(rows), None, "All entries verified"
