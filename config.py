"""
config.py - Central configuration for MediVault.

All constants (paths, roles, permissions, security limits, GDPR settings)
live here so that behaviour can be tuned in one place.
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "hospital.db"          # SQLite database file
KEY_PATH = BASE_DIR / "secret.key"          # Fernet key (git-ignored!)
BACKUP_DIR = BASE_DIR / "backups"           # Timestamped DB backups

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
RETENTION_WARNING_DAYS = 30     # highlight records expiring soon
PRIVACY_POLICY_VERSION = "1.0"  # bump to force users to re-consent

# ---------------------------------------------------------------------------
# Timestamp format used across DB and logs
# ---------------------------------------------------------------------------
TS_FORMAT = "%Y-%m-%d %H:%M:%S"
