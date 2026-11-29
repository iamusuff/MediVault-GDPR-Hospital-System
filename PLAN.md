# Implementation Plan: GDPR-Compliant Mini Hospital Management System

A privacy-first hospital records dashboard demonstrating the CIA Triad and GDPR principles.
**Stack:** Python 3.11 · Streamlit · SQLite · `hashlib` · `cryptography` (Fernet) · pandas · Altair

We follow this plan phase by phase. Every design decision or deviation from the spec is recorded in `report/IMPLEMENTATION_NOTES.md` for the report. Tick a box `[x]` when the item is done and tested.

---

## 0. Key design decisions

| Topic | Decision | Why |
|---|---|---|
| Database | SQLite (`hospital.db`), one file | Zero setup; the assignment asks for the DB file in the submission |
| Passwords | Salted SHA-256 via `hashlib.pbkdf2_hmac` (no plaintext) | Confidentiality. The PDF's sample table shows plaintext passwords; we keep the same usernames and passwords but store only hashes |
| Name / contact / diagnosis at rest | Encrypted with **Fernet** (reversible) | Bonus item + confidentiality at rest |
| Masked display values | `ANON_<id+1000>` for names, `XXX-XXX-1234` for contacts | Matches the examples in the assignment |
| Doctor view | Pseudonym + masked contact + diagnosis | Doctors need the diagnosis to treat patients but not the identity (GDPR pseudonymization, Art. 4(5) / Art. 9(2)(h)) |
| Receptionist view | Patient ID, date added, last modified, consent status only; **no** real or masked personal data; can add/edit via blank fields | "Cannot view sensitive data" (Req 1.iii.c) and "cannot view masked data" (Workflow step 5) |
| Audit log | Append-only table, protected by SQLite triggers that block UPDATE/DELETE, plus a **hash chain** (each row stores the SHA-256 of the previous row) | Integrity: tampering can be detected |
| Fernet key | `secret.key` file, git-ignored, generated on first run | Never push keys to GitHub; included in the final submission zip only |

---

## 1. Project structure

```
IS_Assignment#4/
├── app.py                 # Streamlit entry point (login + routing by role)
├── config.py              # Constants: roles, retention days, paths, lockout limits
├── database.py            # Connection, schema, seed data, CRUD (with try/except)
├── security.py            # Password hashing, Fernet encrypt/decrypt, masking functions
├── audit.py               # log_action(), hash chain, verify_chain()
├── gdpr.py                # Consent, retention timer/purge, right to erasure
├── views/
│   ├── admin_view.py      # Raw + anonymized data, anonymize, audit log, graphs, export
│   ├── doctor_view.py     # Anonymized data only
│   └── receptionist_view.py  # Add/edit forms, non-sensitive list
├── components.py          # Footer (uptime/last sync), consent banner, sidebar
├── Assignment4.ipynb      # Step-by-step commented walkthrough of the system
├── requirements.txt
├── report/                # Report PDF, screenshots, CIA diagram
├── hospital.db            # Generated; included in final submission
├── secret.key             # Generated; NOT on GitHub
├── README.md
└── PLAN.md
```

---

## 2. Database schema

**users**: `user_id INTEGER PK`, `username TEXT UNIQUE NOT NULL`, `password_hash TEXT NOT NULL`, `salt TEXT NOT NULL`, `role TEXT NOT NULL CHECK(role IN ('admin','doctor','receptionist'))`, `failed_attempts INTEGER DEFAULT 0`, `locked_until TEXT`

Seed users: `Umer_admin/admin123` (admin), `Dr. Ali/doc123` (doctor), `Ahmed_recep/rec123` (receptionist)
Fake patients use common generic names (e.g. Hamza Khan, Sara Malik); no real people.

**patients**: `patient_id INTEGER PK`, `name TEXT NOT NULL` (Fernet ciphertext), `contact TEXT NOT NULL` (ciphertext), `diagnosis TEXT NOT NULL` (ciphertext), `anonymized_name TEXT`, `anonymized_contact TEXT`, `date_added TEXT NOT NULL`, `last_modified TEXT`, `retention_until TEXT NOT NULL`, `consent_given INTEGER NOT NULL CHECK(consent_given IN (0,1))`

**logs**: `log_id INTEGER PK`, `user_id INTEGER`, `role TEXT`, `action TEXT NOT NULL`, `timestamp TEXT NOT NULL`, `details TEXT`, `prev_hash TEXT`, `row_hash TEXT NOT NULL`
- Triggers: `BEFORE UPDATE ON logs → RAISE(ABORT)` and `BEFORE DELETE ON logs → RAISE(ABORT)`

**consents**: `user_id`, `accepted_at`, `policy_version` (for the user consent banner)

**system_meta**: `key`, `value` (e.g. `last_sync`, `last_backup`)

---

## 3. Phases and tasks

### Phase 1: Setup ✅ when the environment works
- [x] Git repo + GitHub remote + `.gitignore`
- [x] Virtual env `.venv` + `requirements.txt` (streamlit, cryptography, pandas, altair)
- [x] Folder structure + `config.py`

### Phase 2: Database layer (`database.py`)
- [x] `get_connection()` with `try/except sqlite3.Error`, foreign keys ON
- [x] `init_db()`: create tables, CHECK constraints, log-protection triggers
- [x] `seed_data()`: 3 users (hashed passwords) + 10 fake patients (encrypted)
- [x] CRUD: `add_patient`, `update_patient`, `get_patients`, `delete_patient`, `anonymize_all`, retention queries, consent, meta, `backup_database`
- [x] Every sqlite error is wrapped in `DatabaseError` (with rollback) so the UI can catch it and show a friendly message instead of crashing
- Decision: seeded patients are "legacy paper records" **not yet anonymized** → Admin's "Anonymize Data" button has real work (good for screenshots). New patients are pseudonymized automatically on insert (privacy by design).
- Decision: 2 seed patients are already past retention and 2 are close to expiry, so the retention timer/purge can be demonstrated.

### Phase 3: Security core (`security.py`), Confidentiality
- [x] `hash_password(pw, salt)` / `verify_password()` with PBKDF2-HMAC-SHA256 (done early, needed for seeding)
- [x] `load_or_create_key()` → `secret.key`
- [x] `encrypt(text)` / `decrypt(token)` with Fernet **(BONUS)** + `safe_decrypt()` fallback
- [x] `mask_name(id)` → `ANON_1021`; `mask_contact(c)` → `XXX-XXX-4592`
- [x] `mask_diagnosis()` → `[REDACTED]` for the receptionist view

### Phase 4: Authentication + RBAC (`auth.py`, `app.py`)
- [x] Login page (username/password) inside `try/except`
- [x] Account lockout after 3 failed attempts (5 min), logged
- [x] `st.session_state` holds user_id, username, role (never hash/salt)
- [x] Permission matrix (`config.PERMISSIONS`) + `require_permission()` check before every action
- [x] Logout button; session timeout after 15 min of inactivity
- [x] Placeholder dashboards per role (filled in Phase 6)

### Phase 5: Integrity and audit (`audit.py`)
- [x] `log_action(user_id, role, action, details)` for login, login_failed, logout, view, add, update, anonymize, decrypt, export, delete, purge, consent
- [x] Hash chain: `row_hash = SHA256(prev_hash + user_id + role + action + timestamp + details)`
- [x] `verify_chain()` → shows "✅ Log intact" or "❌ Tampering detected at log #N" (UI button in Admin → Audit Log)
- [x] Input validation (`validation.py`): name (letters/spaces/.'-, 2–50 chars), contact (10–13 digits), diagnosis (2–200 chars, no `< > { } \ ; \``)
- [x] Server-side role check (`auth.require_permission`), so a receptionist can't call an admin function even through the UI
- [x] Audit log details contain **only IDs, never patient PII** (verified by test)

### Phase 6: Role dashboards (`views/`)
**Admin**
- [x] Toggle "Raw data" (decrypted) vs "Anonymized data"
- [x] **"Anonymize Data"** button → fills/refreshes `anonymized_name` / `anonymized_contact` for all rows
- [x] **Integrity Audit Log** table + filter by user/action/date + "Verify chain" button + show-hash toggle
- [x] Export: anonymized CSV, encrypted recovery CSV, raw CSV (behind acknowledgement), audit-log CSV; all logged
- [x] Delete patient (GDPR right to erasure) with confirmation, logged
- [x] Admin can also add/edit patients (Manage Records tab); metrics row

**Doctor**
- [x] Table: pseudonym, masked contact, diagnosis, date added (patient_id omitted: data minimization); un-anonymized records hidden
- [x] Search by pseudonym or diagnosis; views and searches are logged

**Receptionist**
- [x] Add-patient form (validated, encrypted on save, consent checkbox required)
- [x] Edit-patient form: select by patient ID, enter new values (old sensitive values are **not** shown)
- [x] List shows only patient_id, date_added, last_modified, consent status (no real **or masked** data, per workflow step 5)

### Phase 7: Availability
- [x] `try/except` around all DB calls and logins with friendly `st.error` messages + last-resort catch-all in the dashboard (logged as `error`)
- [x] Responsiveness: bootstrap cached with `st.cache_resource`; Fernet key cached in memory; short-lived SQLite connections per operation (thread-safe across Streamlit sessions, no stale handles)
- [x] Backup: CSV download + "Create DB backup" (SQLite online backup → `backups/hospital_<timestamp>.db`), done in Phase 6 Export tab
- [x] **Footer:** DB status 🟢/🔴, system uptime, last sync (auto-updated on every DB write), last backup, page refresh time; on login page and dashboards
- [x] Safety: app refuses to start if `hospital.db` exists but `secret.key` is missing (no silent new key); anonymize never overwrites a good mask if decryption fails

### Phase 8: BONUS features (+2) ⭐ (must do)
- [x] **Fernet reversible anonymization**: data encrypted at rest; admin "Decrypt & reveal a single record" with mandatory purpose (logged); shown once only
- [x] **Real-time activity graphs** (admin Analytics tab, live refresh every 5 s): actions per day stacked by role, actions by type, actions by user, KPI tiles, table view; validated colour-blind-safe palette (light + dark)
- [x] **User consent banner**: privacy notice after login; dashboard blocked until accepted; decline → logged out; stored in `consents` and logged; remembered per policy version
- [x] **Data retention timer**: live countdown ticking every second to the next expiry; per-record days-left progress bar + 🔴/🟠/🟢 status; expired banner; confirmed purge (logged with IDs); configurable retention policy for new records
- [x] (Extra) GDPR rights: right to erasure (Manage Records), subject access JSON export (Art. 15) with purpose, staff consent records table
- [x] (Extra) Purpose required before RAW view ("who accessed what data **and why**", from the scenario)

### Phase 9: UI polish (design system adapted from the author's Astera Studio project)
- [x] Design tokens (Apple system palette) in `.streamlit/config.toml` (light **and** dark) + `ui.py` CSS
- [x] Ambient drifting glow, frosted glass cards, KPI strip, status tiles, badges (icon + word), banners, footer bar
- [x] Sidebar: logo mark, role-specific navigation (selection pill, Phosphor icons, filled when selected), avatar + role, sign out
- [x] Admin tabs → sidebar pages (Overview, Patient records, Manage records, Audit log, Analytics, GDPR & retention, Backup & export); receptionist → 3 pages
- [x] No emojis; Phosphor icons only (same family as Astera; MIT, see THIRD_PARTY_NOTICES.md); text-only buttons
- [x] Apple chart theme for Altair; reduce-motion / reduce-transparency support
- [x] Verified visually with Playwright screenshots in light and dark mode

### Phase 10: Testing (all 3 roles)
- [x] Admin: login, raw/anon toggle, anonymize, decrypt, logs, verify chain, export, graphs, purge
- [x] Doctor: sees only anonymized data; can't reach admin pages (1 nav item + server-side RBAC)
- [x] Receptionist: add/edit works; never sees name/contact/diagnosis (real or masked) on any page
- [x] Wrong password ×3 → lockout; missing key → refuses to start safely; corrupted value → handled
- [x] Try to UPDATE a log row in SQLite → trigger blocks it; tampering detected by hash chain
- [x] Committed test suite in `tests/` (155 checks): `test_data_layer.py`, `test_auth_audit_validation.py`, `test_e2e.py`

### Phase 11: Deliverables
- [x] `Assignment4.ipynb`: step-by-step commented walkthrough, executed (39 cells, 0 errors)
- [x] CIA architecture diagram (`report/diagram.svg` → `report/diagram_cia_layers.png`)
- [x] Screenshots (20, scenario-driven, `tools/capture_screenshots.py` → `report/screenshots/`)
- [x] **Report PDF (5 pages)** built by `report/build_report.py`; personal details from git-ignored `report/student.json` (placeholders until filled in)
- [ ] Optional 2–3 min demo video: **paused at the user's request**
- [x] `README.md` with run instructions, screenshots, structure, tests
- [x] Final submission bundle: `python tools/make_submission.py` → `submission/MediVault_Assignment4(.zip)` (code + fresh `hospital.db` + matching `secret.key` + notebook + report); 166 tests pass from the submitted copy
- [x] Line-by-line compliance audit against the brief: `report/COMPLIANCE_CHECKLIST.md`
- [ ] **Student:** fill in `report/student.json`, run `python report/build_report.py` then `python tools/make_submission.py`

---

## 4. Rubric mapping

| Rubric item (marks) | Covered by |
|---|---|
| Privacy & GDPR Compliance (20) | Consent banner, retention timer/purge, erasure, data minimization, pseudonymization, GDPR table in report |
| Confidentiality (20) | Hashed passwords, Fernet at rest, masking, RBAC, login, lockout |
| Integrity (20) | Audit log of every action, hash chain + verify, immutable-log triggers, CHECK constraints, input validation |
| Availability & Reliability (15) | try/except everywhere, CSV + DB backups, uptime/last-sync footer, cached resources |
| Dashboard & Design (10) | Role dashboards, metrics, graphs, clean UI |
| Documentation & Screenshots (10) | Report, notebook, README |
| Demo Video (5) | 2–3 min walkthrough |
| **Bonus (+2)** | Fernet reversible, activity graphs, consent banner, retention timer |
