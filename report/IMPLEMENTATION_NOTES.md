# Implementation Notes: Design Decisions & Deviations from the Spec

A running record of every place the implementation **differs from or goes beyond** the assignment text, with the reason. The PDF report draws on this file so that evaluators see each difference as a deliberate, justified choice.

Format: **What the spec says → What we did → Why**

---

## A. Database schema

### A1. Passwords are hashed, not stored in plaintext
- **Spec:** the suggested `users` table has a `password` column with values like `admin123`.
- **We did:** `users` stores `password_hash` + `salt` (PBKDF2-HMAC-SHA256, 200,000 iterations, random 16-byte salt per user). The login passwords themselves are unchanged (`admin123`, `doc123`, `rec123`).
- **Why:** storing plaintext passwords breaks Confidentiality and GDPR Art. 32 ("security of processing"). The spec asks us to use `hashlib`, and we use it here.

### A2. Demo usernames changed
- **Spec:** `admin`, `Dr. Bob`, `Alice_recep`.
- **We did:** `Umer_admin`, `Dr. Ali`, `Ahmed_recep`, with the **same roles and passwords**.
- **Why:** localized names only; the behaviour is identical.

### A3. All spec columns kept; extra columns added
Every column from the suggested schema exists with the **same name**. Additions:

| Table | Extra columns | Purpose |
|---|---|---|
| users | `salt`, `failed_attempts`, `locked_until`, `created_at` | Hashing, account lockout |
| patients | `last_modified`, `retention_until`, `consent_given`, `added_by` | Integrity tracking, GDPR retention (Art. 5(1)(e)), consent (Art. 7), accountability |
| logs | `prev_hash`, `row_hash` | Tamper-evident hash chain |

Extra tables: `consents` (user consent banner records) and `system_meta` (last sync / last backup times).

### A4. `name`, `contact`, `diagnosis` columns hold encrypted values
- **Spec:** "Replace **or** encrypt personal data using hashlib or Fernet."
- **We did:** these three columns store **Fernet ciphertext** (encryption at rest). `anonymized_name` / `anonymized_contact` hold the masked values (`ANON_1021`, `XXX-XXX-4592`). Only the Admin's raw view decrypts.
- **Why:** this satisfies both "encrypt" and "mask", and covers the bonus item "Fernet encryption for reversible anonymization". Even someone holding the `.db` file cannot read patient identities without `secret.key`.

### A5. Database-level integrity constraints
- `CHECK` on `role` (only admin/doctor/receptionist), `consent_given` (0/1), `failed_attempts` (≥ 0); `UNIQUE` username; `FOREIGN KEY`s with `PRAGMA foreign_keys = ON`.
- Triggers `logs_block_update` and `logs_block_delete` make the audit log **append-only**.
- **Spec item covered:** Integrity (ii) "Use database constraints or code validation to prevent unauthorized changes". We use **both**.

---

## B. Seed / demo data

### B1. Seeded patients start un-anonymized
- **We did:** the 10 seed patients represent **legacy paper records being migrated** (the scenario in the assignment). Their `anonymized_*` columns are empty until the Admin clicks **"Anonymize Data"** (workflow step 3).
- Patients added through the app afterwards are pseudonymized **automatically at creation** (privacy by design, GDPR Art. 25).
- **Why:** it demonstrates the anonymization workflow with real before/after screenshots.

### B2. Some seed patients are expired or near expiry
- 2 patients are past their retention date and 2 more are within 30 days of it.
- **Why:** it demonstrates the bonus **data retention timer** and purge.

---

## C. Role-based access (RBAC)

### C1. Permission matrix (`config.PERMISSIONS`)
| Permission | Admin | Doctor | Receptionist |
|---|:-:|:-:|:-:|
| View raw (decrypted) data | ✅ | ❌ | ❌ |
| View anonymized data | ✅ | ✅ | ❌ |
| Add / edit patient | ✅ | ❌ | ✅ |
| Anonymize data / decrypt record | ✅ | ❌ | ❌ |
| Delete patient / purge expired | ✅ | ❌ | ❌ |
| Audit log, exports, analytics | ✅ | ❌ | ❌ |

RBAC is enforced **twice**: (1) each role is routed only to its own dashboard, and (2) `auth.require_permission()` is checked server-side before every sensitive action. Denied attempts are written to the audit log as `access_denied`.

### C2. Doctor sees diagnosis, but never identity
- **Spec:** "Doctor: access to anonymized data only"; masking applies to "names, contacts, diagnoses".
- **We did:** the doctor sees `ANON_xxxx`, `XXX-XXX-xxxx` and the diagnosis. Name and contact are never shown.
- **Why:** the doctor needs the diagnosis to treat the patient; the record is **pseudonymized** (GDPR Art. 4(5)) because it cannot be linked to a person without the key. Health data processing for medical care is allowed under GDPR Art. 9(2)(h). The diagnosis **is** masked (`[REDACTED]`) for every role without a medical need.

### C3. Receptionist sees no personal data at all, masked or real
- **Spec:** "Receptionist: add/edit records but cannot view sensitive data" (Req. 1.iii.c) and "cannot view masked data" (Workflow step 5).
- **We did:** the receptionist's list shows only `patient_id`, `date_added`, `last_modified` and consent status. To edit, the receptionist selects a patient ID and types new values; **existing values are never shown**.
- **Why:** this satisfies both wordings of the spec.

---

## D. Authentication & sessions (Phase 4)

| Feature | Detail | CIA link |
|---|---|---|
| Login page | Username + password form; credentials verified against salted hashes | Confidentiality |
| Generic error message | "Invalid username or password" (does not reveal whether the username exists) | Confidentiality |
| Account lockout | 3 wrong passwords → locked 5 minutes; attempts during lock are refused and logged | Confidentiality / Availability (brute-force protection) |
| Session dictionary | Only `user_id`, `username`, `role` are kept in the session (never hash/salt) | Confidentiality |
| Session timeout | Auto-logout after 15 minutes of inactivity (logged as `session_timeout`) | Confidentiality |
| Error handling | `try/except` around login and all DB calls; DB errors show a friendly message instead of a crash | Availability (spec 3.ii) |
| Startup | DB created and seeded automatically on first run; uptime start time recorded | Availability |

---

## E. Audit log (Integrity)

- **Spec:** log user role, timestamp, action type (login, anonymization, update, view).
- **We did:** we log those, plus `login_failed`, `login_blocked`, `account_locked`, `logout`, `session_timeout`, `access_denied`, `add`, `delete`, `decrypt`, `export`, `backup`, `purge`, `consent`, `verify_log`, `system_init`.
- **Hash chain:** each entry stores `prev_hash` and `row_hash = SHA-256(prev_hash | user_id | role | action | timestamp | details)`. `verify_chain()` recomputes the chain and reports the **exact entry** where tampering happened.
- **Tested:** we dropped the trigger and edited log #3 directly in SQLite; `verify_chain()` reported "Entry contents were modified" at log #3.
- **Why two layers:** triggers stop changes made through the app or normal SQL; the hash chain **detects** changes by someone with direct file access.
- Writing a log entry never crashes the app: if it fails, the error is reported and the dashboard continues (availability).

---

## F. Testing evidence (for the report)

| Phase | Automated checks | Result |
|---|---|---|
| 2 (DB + security core) | 24 | All passed |
| 4 (auth, RBAC, lockout, timeout, hash chain, app flow) | 31 | All passed |
