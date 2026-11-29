"""
config.py - Central configuration for MediVault.

All constants (paths, roles, permissions, security limits, GDPR settings)
live here so that behaviour can be tuned in one place.
"""

import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
# Optional override (used for demos/tests so the real database is never touched)
DATA_DIR = Path(os.environ.get("MEDIVAULT_DATA_DIR", BASE_DIR))
DB_PATH = DATA_DIR / "hospital.db"          # SQLite database file
KEY_PATH = DATA_DIR / "secret.key"          # Fernet key (git-ignored!)
BACKUP_DIR = DATA_DIR / "backups"           # Timestamped DB backups

APP_NAME = "MediVault"
APP_TAGLINE = "GDPR-Compliant Hospital Management System"

# ---------------------------------------------------------------------------
# Roles & RBAC permission matrix
# ---------------------------------------------------------------------------
ROLE_ADMIN = "admin"
ROLE_DOCTOR = "doctor"
ROLE_RECEPTIONIST = "receptionist"
ROLES = (ROLE_ADMIN, ROLE_DOCTOR, ROLE_RECEPTIONIST)

# Each permission is checked server-side before an action runs (least privilege).
PERMISSIONS = {
    ROLE_ADMIN: {
        "view_raw",            # see decrypted name/contact/diagnosis
        "view_anonymized",     # see masked data
        "anonymize",           # run the "Anonymize Data" action
        "decrypt_record",      # reveal a single Fernet-encrypted record
        "add_patient",
        "edit_patient",
        "delete_patient",      # GDPR right to erasure
        "purge_expired",       # GDPR retention purge
        "view_audit_log",
        "verify_audit_log",
        "export_data",         # CSV / DB backups
        "view_analytics",      # activity graphs
    },
    ROLE_DOCTOR: {
        "view_anonymized",
    },
    ROLE_RECEPTIONIST: {
        "add_patient",
        "edit_patient",
        "view_basic",          # only ID, pseudonym, date added
    },
}

# ---------------------------------------------------------------------------
# Authentication / session security
# ---------------------------------------------------------------------------
PBKDF2_ITERATIONS = 200_000     # password hashing work factor
MAX_FAILED_ATTEMPTS = 3         # lock account after N wrong passwords
LOCKOUT_MINUTES = 5
SESSION_TIMEOUT_MINUTES = 15    # auto-logout after inactivity

# ---------------------------------------------------------------------------
# Anonymization format
# ---------------------------------------------------------------------------
ANON_PREFIX = "ANON_"
ANON_OFFSET = 1000              # patient_id 21 -> ANON_1021

# ---------------------------------------------------------------------------
# GDPR settings
# ---------------------------------------------------------------------------
DEFAULT_RETENTION_DAYS = 365    # storage limitation (Art. 5(1)(e))
MIN_RETENTION_DAYS = 30
MAX_RETENTION_DAYS = 3650
RETENTION_WARNING_DAYS = 30     # highlight records expiring soon
PRIVACY_POLICY_VERSION = "1.0"  # bump to force users to re-consent

# Staff must state WHY before identifiable data is revealed (accountability, Art. 5(2))
ACCESS_PURPOSES = [
    "Ongoing patient treatment",
    "Data subject access request (Art. 15)",
    "Data correction / rectification (Art. 16)",
    "Legal or regulatory obligation",
    "Internal audit / incident investigation",
]

# Privacy notice shown in the user consent banner (GDPR Art. 7, 12, 13)
PRIVACY_NOTICE = f"""
**{APP_NAME} Staff Privacy Notice (v{PRIVACY_POLICY_VERSION})**

Before using this system, please read how personal data is handled:

- **Purpose:** patient records are processed only for medical treatment and hospital administration.
- **Need-to-know access:** you will see only the data your role requires. Doctors see pseudonymized
  records, receptionists see no personal data, and identifiable data is restricted to administrators.
- **Protection:** names, contacts and diagnoses are encrypted at rest (Fernet); passwords are hashed.
- **Accountability:** every action you take (logins, views, changes, exports) is recorded in a
  tamper-evident audit log together with your username, role and time.
- **Retention:** patient records are kept only for the configured retention period and then purged.
- **Your duty:** do not copy, share or export patient data outside approved purposes.

By clicking **"I accept"** you confirm that you have read this notice and agree to process data
in line with it. If you decline, you will be logged out.
"""

# ---------------------------------------------------------------------------
# Dashboard refresh
# ---------------------------------------------------------------------------
LIVE_REFRESH_SECONDS = 5        # real-time activity graphs refresh interval

# ---------------------------------------------------------------------------
# Timestamp format used across DB and logs
# ---------------------------------------------------------------------------
TS_FORMAT = "%Y-%m-%d %H:%M:%S"
