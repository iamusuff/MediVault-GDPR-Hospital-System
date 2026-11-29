"""
database.py - SQLite data layer for MediVault.

Responsibilities
  * Create the schema (with CHECK / UNIQUE / FOREIGN KEY constraints)
  * Install triggers that make the audit log append-only (integrity)
  * Seed demo users (hashed passwords) and patients (Fernet-encrypted)
  * CRUD helpers for patients, users, consents and system metadata
  * Safe online backups (availability)

Every sqlite3 error is wrapped in DatabaseError so the UI can catch it and show
a friendly message instead of crashing.
"""

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta

import config
import security


class DatabaseError(Exception):
    """Friendly wrapper around low-level sqlite3 errors."""


def now_str() -> str:
    return datetime.now().strftime(config.TS_FORMAT)


# ---------------------------------------------------------------------------
# Connection handling
# ---------------------------------------------------------------------------
def get_connection() -> sqlite3.Connection:
    """Open a connection with foreign keys enforced and dict-like rows."""
    try:
        conn = sqlite3.connect(config.DB_PATH, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn
    except sqlite3.Error as exc:
        raise DatabaseError(f"Could not connect to the database: {exc}") from exc


@contextmanager
def db_cursor():
    """Context manager: commit on success, rollback + DatabaseError on failure."""
    conn = get_connection()
    try:
        yield conn
        # Availability: remember when data was last written ("last synchronization")
        if conn.total_changes > 0:
            conn.execute(
                "INSERT INTO system_meta(key, value) VALUES ('last_sync', ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (now_str(),),
            )
        conn.commit()
    except sqlite3.Error as exc:
        conn.rollback()
        raise DatabaseError(f"Database operation failed: {exc}") from exc
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------
SCHEMA = f"""
CREATE TABLE IF NOT EXISTS users (
    user_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    username         TEXT    NOT NULL UNIQUE,
    password_hash    TEXT    NOT NULL,
    salt             TEXT    NOT NULL,
    role             TEXT    NOT NULL CHECK (role IN ('admin', 'doctor', 'receptionist')),
    failed_attempts  INTEGER NOT NULL DEFAULT 0 CHECK (failed_attempts >= 0),
    locked_until     TEXT,
    created_at       TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS patients (
    patient_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name                TEXT    NOT NULL,              -- Fernet ciphertext
    contact             TEXT    NOT NULL,              -- Fernet ciphertext
    diagnosis           TEXT    NOT NULL,              -- Fernet ciphertext
    anonymized_name     TEXT,                          -- e.g. ANON_1021
    anonymized_contact  TEXT,                          -- e.g. XXX-XXX-4592
    anonymized_diagnosis TEXT,                         -- generalized category, e.g. Respiratory
    date_added          TEXT    NOT NULL,
    last_modified       TEXT,
    retention_until     TEXT    NOT NULL,              -- GDPR storage limitation
    consent_given       INTEGER NOT NULL DEFAULT 0 CHECK (consent_given IN (0, 1)),
    added_by            INTEGER REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS logs (
    log_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER REFERENCES users(user_id),      -- NULL for unknown-user login attempts
    role       TEXT    CHECK (role IS NULL OR role IN ('admin', 'doctor', 'receptionist', 'system')),
    action     TEXT    NOT NULL,
    timestamp  TEXT    NOT NULL,
    details    TEXT,
    prev_hash  TEXT    NOT NULL,                       -- hash of previous log row
    row_hash   TEXT    NOT NULL UNIQUE                 -- SHA-256 of this row + prev_hash
);

CREATE TABLE IF NOT EXISTS consents (
    consent_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(user_id),
    policy_version  TEXT    NOT NULL,
    accepted_at     TEXT    NOT NULL,
    UNIQUE (user_id, policy_version)
);

CREATE TABLE IF NOT EXISTS system_meta (
    key    TEXT PRIMARY KEY,
    value  TEXT
);

-- Integrity: the audit log is append-only. Any UPDATE/DELETE is rejected.
CREATE TRIGGER IF NOT EXISTS logs_block_update
BEFORE UPDATE ON logs
BEGIN
    SELECT RAISE(ABORT, 'Audit log is append-only: UPDATE is not allowed');
END;

CREATE TRIGGER IF NOT EXISTS logs_block_delete
BEFORE DELETE ON logs
BEGIN
    SELECT RAISE(ABORT, 'Audit log is append-only: DELETE is not allowed');
END;

CREATE INDEX IF NOT EXISTS idx_logs_timestamp ON logs(timestamp);
CREATE INDEX IF NOT EXISTS idx_patients_retention ON patients(retention_until);
"""

# Demo accounts (passwords are hashed before storage - never saved as plaintext)
SEED_USERS = [
    ("Umer_admin", "admin123", config.ROLE_ADMIN),
    ("Dr. Ali", "doc123", config.ROLE_DOCTOR),
    ("Ahmed_recep", "rec123", config.ROLE_RECEPTIONIST),
]

# Fictional patients "migrated from paper records".
# (name, contact, diagnosis, days_ago_added) - a few are old enough to be
# expired / expiring soon so the GDPR retention timer can be demonstrated.
SEED_PATIENTS = [
    ("Hamza Khan",     "0300-1234567", "Hypertension",            370),
    ("Sara Malik",     "0321-4564592", "Type 2 Diabetes",         368),
    ("Bilal Hussain",  "0333-7788123", "Asthma",                  345),
    ("Ayesha Siddiqui","0345-9012345", "Migraine",                340),
    ("Usman Tariq",    "0312-5566778", "Fractured left wrist",    200),
    ("Fatima Raza",    "0301-2233445", "Iron-deficiency anemia",  120),
    ("Zainab Qureshi", "0322-6677889", "Allergic rhinitis",        60),
    ("Hassan Javed",   "0335-1122334", "Gastritis",                30),
    ("Maryam Iqbal",   "0346-9988776", "Dengue fever",             10),
    ("Ali Raza Shah",  "0313-4455667", "Community-acquired pneumonia", 2),
]


def init_db() -> bool:
    """Create tables/triggers and seed demo data on first run.
    Returns True if the database was freshly seeded."""
    with db_cursor() as conn:
        conn.executescript(SCHEMA)
        _migrate(conn)
        user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        seeded = user_count == 0
        if seeded:
            _seed(conn)
        conn.execute(
            "INSERT OR IGNORE INTO system_meta(key, value) VALUES ('db_created', ?)",
            (now_str(),),
        )
    return seeded


def _migrate(conn: sqlite3.Connection) -> None:
    """Upgrade databases created by older versions (adds new columns safely)."""
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(patients)")}
    if "anonymized_diagnosis" not in cols:
        conn.execute("ALTER TABLE patients ADD COLUMN anonymized_diagnosis TEXT")
        # Records that were already anonymized get their category now
        for r in conn.execute("SELECT patient_id, diagnosis FROM patients WHERE anonymized_name IS NOT NULL").fetchall():
            category = security.generalize_diagnosis(security.safe_decrypt(r["diagnosis"], placeholder=""))
            conn.execute("UPDATE patients SET anonymized_diagnosis = ? WHERE patient_id = ?", (category, r["patient_id"]))


def _seed(conn: sqlite3.Connection) -> None:
    ts = now_str()
    for username, password, role in SEED_USERS:
        salt = security.generate_salt()
        conn.execute(
            "INSERT INTO users(username, password_hash, salt, role, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (username, security.hash_password(password, salt), salt, role, ts),
        )

    # Seeded patients are NOT anonymized yet: they represent legacy paper
    # records, so the Admin's "Anonymize Data" action has work to do.
    for name, contact, diagnosis, days_ago in SEED_PATIENTS:
        added = datetime.now() - timedelta(days=days_ago)
        retention = added + timedelta(days=config.DEFAULT_RETENTION_DAYS)
        conn.execute(
            "INSERT INTO patients(name, contact, diagnosis, date_added, retention_until, "
            "consent_given, added_by) VALUES (?, ?, ?, ?, ?, 1, NULL)",
            (
                security.encrypt(name),
                security.encrypt(contact),
                security.encrypt(diagnosis),
                added.strftime(config.TS_FORMAT),
                retention.strftime(config.TS_FORMAT),
            ),
        )


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------
def get_user_by_username(username: str):
    with db_cursor() as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    return dict(row) if row else None


def get_all_users() -> list:
    with db_cursor() as conn:
        rows = conn.execute("SELECT user_id, username, role FROM users ORDER BY user_id").fetchall()
    return [dict(r) for r in rows]


def set_login_state(user_id: int, failed_attempts: int, locked_until=None) -> None:
    with db_cursor() as conn:
        conn.execute(
            "UPDATE users SET failed_attempts = ?, locked_until = ? WHERE user_id = ?",
            (failed_attempts, locked_until, user_id),
        )


# ---------------------------------------------------------------------------
# Patients
# ---------------------------------------------------------------------------
def add_patient(name: str, contact: str, diagnosis: str, consent_given: bool,
                added_by: int, retention_days: int = config.DEFAULT_RETENTION_DAYS) -> int:
    """Encrypt and insert a new patient. New records are pseudonymized at
    creation (privacy by design). Returns the new patient_id."""
    added = datetime.now()
    retention = added + timedelta(days=retention_days)
    with db_cursor() as conn:
        cur = conn.execute(
            "INSERT INTO patients(name, contact, diagnosis, date_added, last_modified, "
            "retention_until, consent_given, added_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                security.encrypt(name),
                security.encrypt(contact),
                security.encrypt(diagnosis),
                added.strftime(config.TS_FORMAT),
                added.strftime(config.TS_FORMAT),
                retention.strftime(config.TS_FORMAT),
                1 if consent_given else 0,
                added_by,
            ),
        )
        patient_id = cur.lastrowid
        conn.execute(
            "UPDATE patients SET anonymized_name = ?, anonymized_contact = ?, anonymized_diagnosis = ? "
            "WHERE patient_id = ?",
            (security.mask_name(patient_id), security.mask_contact(contact),
             security.generalize_diagnosis(diagnosis), patient_id),
        )
    return patient_id


def update_patient(patient_id: int, name=None, contact=None, diagnosis=None) -> list:
    """Update only the fields provided (others keep their encrypted values).
    Returns the list of changed field names (used for the audit log)."""
    fields, params, changed = [], [], []
    if name:
        fields.append("name = ?"); params.append(security.encrypt(name)); changed.append("name")
    if contact:
        fields += ["contact = ?", "anonymized_contact = ?"]
        params += [security.encrypt(contact), security.mask_contact(contact)]
        changed.append("contact")
    if diagnosis:
        fields += ["diagnosis = ?", "anonymized_diagnosis = ?"]
        params += [security.encrypt(diagnosis), security.generalize_diagnosis(diagnosis)]
        changed.append("diagnosis")
    if not fields:
        return []
    fields.append("last_modified = ?")
    params += [now_str(), patient_id]
    with db_cursor() as conn:
        cur = conn.execute(f"UPDATE patients SET {', '.join(fields)} WHERE patient_id = ?", params)
        if cur.rowcount == 0:
            raise DatabaseError(f"Patient {patient_id} does not exist.")
    return changed


def get_patients() -> list:
    """Return all patient rows (sensitive columns still encrypted).
    The role-specific views decide what to decrypt or mask."""
    with db_cursor() as conn:
        rows = conn.execute("SELECT * FROM patients ORDER BY patient_id").fetchall()
    return [dict(r) for r in rows]


def get_patient(patient_id: int):
    with db_cursor() as conn:
        row = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (patient_id,)).fetchone()
    return dict(row) if row else None


def delete_patient(patient_id: int) -> bool:
    """GDPR Art. 17 - right to erasure. Returns True if a row was deleted."""
    with db_cursor() as conn:
        cur = conn.execute("DELETE FROM patients WHERE patient_id = ?", (patient_id,))
    return cur.rowcount > 0


def anonymize_all() -> int:
    """Admin action: (re)compute pseudonyms + masked contacts for every patient.
    Returns the number of records that were not anonymized before."""
    newly = 0
    with db_cursor() as conn:
        rows = conn.execute(
            "SELECT patient_id, contact, diagnosis, anonymized_name, anonymized_contact, anonymized_diagnosis "
            "FROM patients"
        ).fetchall()
        for r in rows:
            if r["anonymized_name"] is None:
                newly += 1
            try:
                contact_mask = security.mask_contact(security.decrypt(r["contact"]))
            except security.DecryptionError:
                # Never overwrite a good mask with garbage if decryption fails (integrity)
                contact_mask = r["anonymized_contact"] or "XXX-XXX-XXXX"
            try:
                category = security.generalize_diagnosis(security.decrypt(r["diagnosis"]))
            except security.DecryptionError:
                category = r["anonymized_diagnosis"] or "General medicine"
            conn.execute(
                "UPDATE patients SET anonymized_name = ?, anonymized_contact = ?, anonymized_diagnosis = ? "
                "WHERE patient_id = ?",
                (security.mask_name(r["patient_id"]), contact_mask, category, r["patient_id"]),
            )
    return newly


def get_expired_patient_ids(reference_time=None) -> list:
    ref = (reference_time or datetime.now()).strftime(config.TS_FORMAT)
    with db_cursor() as conn:
        rows = conn.execute(
            "SELECT patient_id FROM patients WHERE retention_until <= ?", (ref,)
        ).fetchall()
    return [r["patient_id"] for r in rows]


def delete_patients(patient_ids: list) -> int:
    """Bulk delete (used by the GDPR retention purge)."""
    if not patient_ids:
        return 0
    placeholders = ",".join("?" * len(patient_ids))
    with db_cursor() as conn:
        cur = conn.execute(f"DELETE FROM patients WHERE patient_id IN ({placeholders})", patient_ids)
    return cur.rowcount


# ---------------------------------------------------------------------------
# Consent (user consent banner - GDPR Art. 7)
# ---------------------------------------------------------------------------
def has_consented(user_id: int, policy_version: str = config.PRIVACY_POLICY_VERSION) -> bool:
    with db_cursor() as conn:
        row = conn.execute(
            "SELECT 1 FROM consents WHERE user_id = ? AND policy_version = ?",
            (user_id, policy_version),
        ).fetchone()
    return row is not None


def get_consents() -> list:
    """All staff consent records (demonstrable consent, Art. 7(1))."""
    with db_cursor() as conn:
        rows = conn.execute(
            "SELECT u.username, u.role, c.policy_version, c.accepted_at "
            "FROM consents c JOIN users u ON u.user_id = c.user_id ORDER BY c.accepted_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def record_consent(user_id: int, policy_version: str = config.PRIVACY_POLICY_VERSION) -> None:
    with db_cursor() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO consents(user_id, policy_version, accepted_at) VALUES (?, ?, ?)",
            (user_id, policy_version, now_str()),
        )


# ---------------------------------------------------------------------------
# System metadata (last sync, last backup ...)
# ---------------------------------------------------------------------------
def set_meta(key: str, value: str) -> None:
    with db_cursor() as conn:
        conn.execute(
            "INSERT INTO system_meta(key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )


def get_meta(key: str, default=None):
    with db_cursor() as conn:
        row = conn.execute("SELECT value FROM system_meta WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def health_check() -> bool:
    """Lightweight availability probe used by the dashboard footer."""
    try:
        with db_cursor() as conn:
            conn.execute("SELECT 1").fetchone()
        return True
    except DatabaseError:
        return False


# ---------------------------------------------------------------------------
# Backups (availability / recovery)
# ---------------------------------------------------------------------------
def backup_database() -> str:
    """Create a consistent copy of the live DB using SQLite's online backup API."""
    config.BACKUP_DIR.mkdir(exist_ok=True)
    target = config.BACKUP_DIR / f"hospital_{datetime.now():%Y%m%d_%H%M%S}.db"
    src = get_connection()
    try:
        dst = sqlite3.connect(target)
        try:
            src.backup(dst)
        finally:
            dst.close()
    except sqlite3.Error as exc:
        raise DatabaseError(f"Backup failed: {exc}") from exc
    finally:
        src.close()
    set_meta("last_backup", now_str())
    return str(target)
