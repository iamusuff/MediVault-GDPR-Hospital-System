"""
security.py - Confidentiality toolkit for MediVault.

Provides:
  * Password hashing   - PBKDF2-HMAC-SHA256 with a random per-user salt (hashlib)
  * Reversible encryption of personal data at rest - Fernet (AES-128-CBC + HMAC-SHA256)
  * Data masking / pseudonymization - ANON_1021, XXX-XXX-4592, [REDACTED]
  * SHA-256 helper used by the tamper-evident audit log
"""

import hashlib
import hmac
import re
import secrets

from cryptography.fernet import Fernet, InvalidToken

import config


class DecryptionError(Exception):
    """Raised when ciphertext cannot be decrypted (wrong key or tampered data)."""


# ---------------------------------------------------------------------------
# 1. Password hashing (never store plaintext passwords)
# ---------------------------------------------------------------------------
def generate_salt() -> str:
    """Return a random 16-byte salt as hex."""
    return secrets.token_hex(16)


def hash_password(password: str, salt: str) -> str:
    """Derive a password hash using PBKDF2-HMAC-SHA256."""
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        config.PBKDF2_ITERATIONS,
    )
    return digest.hex()


def verify_password(password: str, salt: str, stored_hash: str) -> bool:
    """Constant-time comparison to prevent timing attacks."""
    return hmac.compare_digest(hash_password(password, salt), stored_hash)


# ---------------------------------------------------------------------------
# 2. Fernet encryption (reversible anonymization - BONUS)
# ---------------------------------------------------------------------------
_fernet = None


def load_or_create_key() -> bytes:
    """Load the Fernet key from disk, or generate and save a new one."""
    key_path = config.KEY_PATH
    if key_path.exists():
        return key_path.read_bytes().strip()
    key = Fernet.generate_key()
    key_path.write_bytes(key)
    return key


def _get_fernet() -> Fernet:
    global _fernet
    if _fernet is None:
        _fernet = Fernet(load_or_create_key())
    return _fernet


def encrypt(plaintext: str) -> str:
    """Encrypt a string and return the token as text (safe to store in SQLite)."""
    return _get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt(token: str) -> str:
    """Decrypt a Fernet token. Raises DecryptionError on failure."""
    try:
        return _get_fernet().decrypt(token.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError, AttributeError) as exc:
        raise DecryptionError("Unable to decrypt value (invalid key or corrupted data).") from exc


def safe_decrypt(token: str, placeholder: str = "[DECRYPTION FAILED]") -> str:
    """Decrypt, but return a placeholder instead of crashing (availability)."""
    try:
        return decrypt(token)
    except DecryptionError:
        return placeholder


# ---------------------------------------------------------------------------
# 3. Data masking / pseudonymization
# ---------------------------------------------------------------------------
def mask_name(patient_id: int) -> str:
    """Pseudonymize a patient: id 21 -> 'ANON_1021'."""
    return f"{config.ANON_PREFIX}{int(patient_id) + config.ANON_OFFSET}"


def mask_contact(contact: str) -> str:
    """Keep only the last 4 digits: '0321-4564592' -> 'XXX-XXX-4592'."""
    digits = re.sub(r"\D", "", contact or "")
    return f"XXX-XXX-{digits[-4:]}" if len(digits) >= 4 else "XXX-XXX-XXXX"


def mask_diagnosis(_diagnosis: str = "") -> str:
    """Diagnosis is fully hidden from roles that do not need it."""
    return "[REDACTED]"


# Generalization (a standard anonymization technique): the exact diagnosis is
# replaced by a broad clinical category, so the anonymized record stays useful
# for care while no longer revealing the specific condition.
DIAGNOSIS_CATEGORIES = [
    ("Infectious disease", ("dengue", "malaria", "typhoid", "covid", "tuberculosis", "infection", "hepatitis")),
    ("Respiratory", ("asthma", "pneumonia", "bronchitis", "copd", "flu", "influenza", "cough", "lung")),
    ("Cardiovascular", ("hypertension", "heart", "cardiac", "angina", "arrhythmia", "stroke", "blood pressure")),
    ("Endocrine & metabolic", ("diabetes", "thyroid", "obesity", "cholesterol")),
    ("Neurological", ("migraine", "epilepsy", "seizure", "headache", "parkinson", "neuropathy")),
    ("Musculoskeletal & injury", ("fracture", "sprain", "arthritis", "injury", "back pain", "dislocation")),
    ("Haematology", ("anemia", "anaemia", "thalassemia", "haemophilia", "hemophilia")),
    ("Allergy & immunology", ("allerg", "rhinitis", "eczema", "urticaria")),
    ("Gastrointestinal", ("gastritis", "ulcer", "colitis", "diarrh", "reflux", "ibs")),
]


def generalize_diagnosis(diagnosis: str) -> str:
    """'Type 2 Diabetes' -> 'Endocrine & metabolic'; unknown -> 'General medicine'."""
    text = (diagnosis or "").lower()
    for category, keywords in DIAGNOSIS_CATEGORIES:
        if any(k in text for k in keywords):
            return category
    return "General medicine"


# ---------------------------------------------------------------------------
# 4. Hash helper (audit-log hash chain)
# ---------------------------------------------------------------------------
def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
