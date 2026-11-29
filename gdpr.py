"""
gdpr.py - GDPR features (BONUS) built on top of the data layer.

  * Data retention timer / purge   - storage limitation, Art. 5(1)(e)
  * Reversible decryption (Fernet) - controlled re-identification, with a purpose
  * Subject access export          - right of access, Art. 15
  * Consent records                - demonstrable consent, Art. 7(1)

Every function that touches identifiable data checks RBAC and writes an
audit entry recording WHO did it and WHY (the stated purpose).
"""

import json
from datetime import datetime

import audit
import auth
import config
import database as db
import security


# ---------------------------------------------------------------------------
# Retention policy
# ---------------------------------------------------------------------------
def get_retention_days() -> int:
    try:
        return int(db.get_meta("retention_days", config.DEFAULT_RETENTION_DAYS))
    except (TypeError, ValueError):
        return config.DEFAULT_RETENTION_DAYS


def set_retention_days(user: dict, days: int) -> None:
    auth.require_permission(user, "purge_expired")
    if not config.MIN_RETENTION_DAYS <= days <= config.MAX_RETENTION_DAYS:
        raise ValueError(f"Retention must be between {config.MIN_RETENTION_DAYS} and "
                         f"{config.MAX_RETENTION_DAYS} days.")
    old = get_retention_days()
    db.set_meta("retention_days", str(days))
    audit.log_action(user["user_id"], user["role"], audit.UPDATE,
                     f"Retention policy for new records changed: {old} -> {days} days")


def retention_info(retention_until: str, now: datetime = None) -> dict:
    """Seconds/days left and a status label for one record."""
    now = now or datetime.now()
    seconds_left = (datetime.strptime(retention_until, config.TS_FORMAT) - now).total_seconds()
    days_left = seconds_left / 86400
    if seconds_left <= 0:
        status = "expired"
    elif days_left <= config.RETENTION_WARNING_DAYS:
        status = "expiring"
    else:
        status = "active"
    return {"seconds_left": seconds_left, "days_left": days_left, "status": status}


def format_countdown(seconds: float) -> str:
    seconds = max(0, int(seconds))
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{days}d {hours:02d}:{minutes:02d}:{secs:02d}"


def purge_expired(user: dict) -> list:
    """Delete every record past its retention date. Returns the purged IDs."""
    auth.require_permission(user, "purge_expired")
    ids = db.get_expired_patient_ids()
    count = db.delete_patients(ids)
    audit.log_action(user["user_id"], user["role"], audit.PURGE,
                     f"Purged {count} expired record(s) {['#%d' % i for i in ids]} "
                     "under retention policy (GDPR Art. 5(1)(e))")
    return ids


# ---------------------------------------------------------------------------
# Reversible anonymization & data-subject rights
# ---------------------------------------------------------------------------
def _require_purpose(purpose: str) -> str:
    purpose = (purpose or "").strip()
    if not purpose:
        raise ValueError("A purpose must be stated before identifiable data is revealed.")
    return purpose


def decrypt_record(user: dict, patient_id: int, purpose: str) -> dict:
    """Fernet re-identification of ONE record, with a logged purpose."""
    auth.require_permission(user, "decrypt_record")
    purpose = _require_purpose(purpose)
    row = db.get_patient(patient_id)
    if row is None:
        raise ValueError(f"Patient #{patient_id} does not exist.")
    audit.log_action(user["user_id"], user["role"], audit.DECRYPT,
                     f"Decrypted patient #{patient_id} - purpose: {purpose}")
    return {
        "patient_id": row["patient_id"],
        "pseudonym": row["anonymized_name"],
        "name": security.safe_decrypt(row["name"]),
        "contact": security.safe_decrypt(row["contact"]),
        "diagnosis": security.safe_decrypt(row["diagnosis"]),
    }


def subject_access_export(user: dict, patient_id: int, purpose: str) -> bytes:
    """GDPR Art. 15: everything held about one patient, as JSON."""
    auth.require_permission(user, "export_data")
    purpose = _require_purpose(purpose)
    row = db.get_patient(patient_id)
    if row is None:
        raise ValueError(f"Patient #{patient_id} does not exist.")
    info = retention_info(row["retention_until"])
    payload = {
        "export_type": "GDPR Art. 15 subject access request",
        "generated_at": db.now_str(),
        "controller": config.APP_NAME,
        "patient": {
            "patient_id": row["patient_id"],
            "name": security.safe_decrypt(row["name"]),
            "contact": security.safe_decrypt(row["contact"]),
            "diagnosis": security.safe_decrypt(row["diagnosis"]),
            "pseudonym": row["anonymized_name"],
            "date_added": row["date_added"],
            "last_modified": row["last_modified"],
            "consent_given": bool(row["consent_given"]),
        },
        "processing": {
            "purpose": "Medical treatment and hospital administration",
            "legal_basis": "GDPR Art. 6(1)(a) consent; Art. 9(2)(h) health care",
            "storage": "Name, contact and diagnosis encrypted at rest (Fernet)",
            "retention_until": row["retention_until"],
            "retention_status": info["status"],
            "recipients": "Hospital staff on a need-to-know basis (role-based access)",
        },
    }
    audit.log_action(user["user_id"], user["role"], audit.EXPORT,
                     f"Subject access export for patient #{patient_id} - purpose: {purpose}")
    return json.dumps(payload, indent=2).encode("utf-8")


def subject_access_filename(patient_id: int) -> str:
    return f"subject_access_patient_{patient_id}_{datetime.now():%Y%m%d_%H%M%S}.json"
