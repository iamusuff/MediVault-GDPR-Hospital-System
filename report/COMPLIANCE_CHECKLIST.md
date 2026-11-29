# Compliance checklist: Assignment 4 brief → MediVault

Every requirement in the assignment PDF, in the PDF's order, with where it is implemented and how it was verified.
Verification: **T** = automated test in `tests/`, **N** = shown in `Assignment4.ipynb`, **S** = screenshot in the report, **R** = explained in the report.

## Project description

| # | Requirement | Implementation | Verified |
|---|---|---|---|
| 1 | Connects to a secure database (SQLite or MySQL) | SQLite `hospital.db`; PII encrypted, passwords hashed, constraints, foreign keys on (`database.py`) | T, N |
| 2 | Uses role-based access control (RBAC) | Permission matrix `config.PERMISSIONS`; role-specific navigation; `auth.require_permission()` before every action | T, N, S |
| 3 | Applies data anonymization/masking | Pseudonymization, contact masking, diagnosis generalization; Admin "Anonymize Data" | T, N, S |
| 4 | Maintains secure logs for integrity and auditability | Append-only, hash-chained `logs` table; Integrity Audit Log with verification | T, N, S |
| 5 | Availability via stable data retrieval and exception handling | `DatabaseError` wrapper, try/except, backups, health footer | T, N |

## 1. Confidentiality

| # | Requirement | Implementation | Verified |
|---|---|---|---|
| 1.i | Replace or encrypt personal data using hashlib or Fernet | **Both**: hashlib PBKDF2 for passwords; Fernet for name, contact, diagnosis | T, N |
| 1.ii | Masking of names, contacts, diagnoses; Name → `ANON_1021`; Contact → `XXX-XXX-4592` | `mask_name` → `ANON_1021` (exact format), `mask_contact` → `XXX-XXX-4592` (exact format), diagnosis → category (generalization) | T (exact formats asserted), S |
| 1.iii.a | Admin: full access to raw & anonymized data | Patient records page: Anonymized / Raw toggle (raw after stating a purpose) + single-record decryption | T, S |
| 1.iii.b | Doctor: access to anonymized data only | Doctor page shows pseudonym, masked contact, diagnosis category; un-anonymized records hidden; test asserts no real name, contact or exact diagnosis visible | T, S |
| 1.iii.c | Receptionist: add/edit records but cannot view sensitive data | Register / Update / Records pages; existing values never shown; test asserts no real **or masked** PII on any receptionist page | T, S |
| 1.iv | Login page for user authentication | Login page; salted-hash verification; lockout after 3 failures | T, S |

## 2. Integrity

| # | Requirement | Implementation | Verified |
|---|---|---|---|
| 2.i | Activity logs of all user actions: role, timestamp, action type (login, anonymization, update, view) | `audit.log_action` records user, role, timestamp, action, details for login, failed login, lockout, view, add, update, anonymize, decrypt, export, backup, purge, delete, consent, verify, timeout | T (each action type asserted), N |
| 2.ii | Database constraints or code validation to prevent unauthorized changes | **Both**: CHECK/UNIQUE/FK constraints + append-only triggers; `validation.py` + server-side RBAC | T, N |
| 2.iii | Display an "Integrity Audit Log" (Admin only) | Page titled exactly **"Integrity Audit Log"**, Admin-only; filters, verification, export | T, S |

## 3. Availability

| # | Requirement | Implementation | Verified |
|---|---|---|---|
| 3.i | Dashboard and database remain responsive | Cached startup, short-lived connections, live sections refresh only on their own page | Manual + T |
| 3.ii | Error handling (try/except) for failed logins or DB errors | Login wrapped in try/except; all sqlite errors → friendly `DatabaseError`; last-resort handler | T, N |
| 3.iii | Data backup/export option (CSV download) for recovery | CSV downloads (encrypted recovery copy, anonymized, raw with acknowledgement, audit log) + SQLite backup | T, S |
| 3.iv | System uptime or last synchronization time in the dashboard footer | Footer on every page: DB status, **uptime**, **last sync**, last backup | T, S |

## Suggested database schema

| Table | Suggested columns | Status |
|---|---|---|
| users | user_id, username, password, role | All kept; `password` stored as `password_hash` + `salt` (hashing, see R §7) |
| patients | patient_id, name, contact, diagnosis, anonymized_name, anonymized_contact, date_added | **All kept with the same names**; plus anonymized_diagnosis, last_modified, retention_until, consent_given, added_by |
| logs | log_id, user_id, role, action, timestamp, details | **All kept with the same names**; plus prev_hash, row_hash (hash chain) |

## Example workflow

| Step | Requirement | Status |
|---|---|---|
| 1 | User logs in → authentication verifies credentials and assigns role | Yes (T) |
| 2 | Role defines permitted views/actions (RBAC) | Yes (T: nav options per role + server-side denials) |
| 3 | Admin triggers "Anonymize Data" → sensitive fields masked or encrypted | Button labelled exactly **"Anonymize Data"** (T, S before/after) |
| 4 | Doctor views anonymized patient data | Yes (T, S) |
| 5 | Receptionist adds/edits records but cannot view masked data | Yes: no masked data either (T) |
| 6 | All actions are timestamped and stored in logs | Yes (T) |
| 7 | Admin can review audit logs and export them securely | Integrity Audit Log + Admin-only, logged CSV export with hash chain and SHA-256 checksum (T, S) |

## Deliverables

| # | Deliverable | Where |
|---|---|---|
| 1 | Source code folder (.py files + database file) | Project folder: `*.py`, `views/`, `hospital.db` (+ `secret.key`, needed to read the encrypted data) |
| 2 | PDF report (3–5 pages): CIA overview diagram, screenshots of login / anonymization / log screens, CIA & GDPR discussion | `report/MediVault_Report.pdf`, **5 pages**: Fig. 1 diagram; Figs. 2 (login), 4–5 (anonymization), 7 (log); §2 CIA, §4 GDPR |
| 3 | Short demo video (optional) | Paused; add the Drive link to `report/student.json` → `demo_video_link` and rebuild |
| 4 | Assignment4.ipynb with proper steps/comments | `Assignment4.ipynb`: 14 steps, executed, 0 errors |

## Bonus (+2)

| Bonus item | Status |
|---|---|
| Fernet encryption for reversible anonymization | Done: data encrypted at rest; Admin decrypts one record with a purpose (T, S Fig. 8) |
| Real-time activity graphs (e.g. user actions per day) | Done: actions per day by role + by type + by user, refresh every 5 s (T, S Fig. 11) |
| GDPR: data retention timer | Done: live countdown, per-record timers, purge (T, S Fig. 12) |
| GDPR: user consent banner | Done: blocks the dashboard until accepted (T, S Fig. 3) |

## Rubric coverage

| Component (marks) | Main evidence |
|---|---|
| Privacy & GDPR compliance (20) | Report §4 table; consent, retention, erasure, access export, minimization, no PII in logs |
| Confidentiality (20) | Hashing, Fernet, masking (exact formats), RBAC, login, lockout, purpose of access |
| Integrity (20) | Full action logging, constraints + validation, append-only triggers, hash chain, Integrity Audit Log |
| Availability & reliability (15) | Error handling, backups and CSV exports, uptime / last-sync footer, missing-key guard |
| Dashboard functionality & design (10) | Three role dashboards, Overview, Analytics; design system in light and dark mode |
| Documentation & screenshots (10) | 5-page report, notebook, README, IMPLEMENTATION_NOTES.md, this checklist |
| Presentation / demo / video (5) | Video paused at the user's request; everything else ready for a demo |

## Things only the student can do before submitting
1. Fill in `report/student.json` (name, roll number, section, instructor, optional video link) and rebuild the report.
2. (Optional) Record the demo video, upload it to Drive and add the link.
3. Submit the folder / zip produced by `tools/make_submission.py`.
