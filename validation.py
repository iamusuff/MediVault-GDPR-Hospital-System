"""
validation.py - Input validation (Integrity: "code validation to prevent
unauthorized or invalid changes").

Every value entered in a form is checked here before it reaches the database.
Each validator returns (clean_value, error_message_or_None).
"""

import re

NAME_RE = re.compile(r"^[A-Za-z][A-Za-z .'\-]{1,49}$")      # 2-50 chars, letters + . ' - space
CONTACT_CHARS_RE = re.compile(r"^\+?[\d\s\-]+$")             # digits, spaces, dashes, optional +
FORBIDDEN_TEXT_RE = re.compile(r"[<>{}\\;`]|[\x00-\x1f]")    # markup / control / injection-ish chars


def _squash(value: str) -> str:
    """Trim and collapse repeated whitespace."""
    return re.sub(r"\s+", " ", (value or "").strip())


def validate_name(value: str):
    v = _squash(value)
    if not v:
        return v, "Name is required."
    if not NAME_RE.match(v):
        return v, "Name must be 2-50 characters: letters, spaces, apostrophes, dots or hyphens only."
    return v, None


def validate_contact(value: str):
    v = _squash(value)
    if not v:
        return v, "Contact number is required."
    if not CONTACT_CHARS_RE.match(v):
        return v, "Contact may contain only digits, spaces, dashes and a leading '+'."
    digits = re.sub(r"\D", "", v)
    if not 10 <= len(digits) <= 13:
        return v, "Contact must contain 10-13 digits (e.g. 0300-1234567 or +92 300 1234567)."
    return v, None


def validate_diagnosis(value: str):
    v = _squash(value)
    if not v:
        return v, "Diagnosis is required."
    if not 2 <= len(v) <= 200:
        return v, "Diagnosis must be 2-200 characters."
    if FORBIDDEN_TEXT_RE.search(v):
        return v, "Diagnosis contains forbidden characters (< > { } \\ ; `)."
    return v, None


def validate_patient(name: str, contact: str, diagnosis: str, partial: bool = False):
    """Validate a whole patient record.

    partial=True is used by the edit form: blank fields mean "keep the current
    value" and are skipped. Returns (clean_values_dict, list_of_errors)."""
    clean, errors = {}, []
    for field, raw, fn in (("name", name, validate_name),
                           ("contact", contact, validate_contact),
                           ("diagnosis", diagnosis, validate_diagnosis)):
        if partial and not _squash(raw):
            clean[field] = None
            continue
        value, err = fn(raw)
        clean[field] = value
        if err:
            errors.append(err)
    return clean, errors
