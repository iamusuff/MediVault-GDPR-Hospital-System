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
| View anonymized data (pseudonym, masked contact, diagnosis category) | ✅ | ✅ | ❌ |
| Add / edit patient | ✅ | ❌ | ✅ |
| Anonymize data / decrypt record | ✅ | ❌ | ❌ |
| Delete patient / purge expired | ✅ | ❌ | ❌ |
| Audit log, exports, analytics | ✅ | ❌ | ❌ |

RBAC is enforced **twice**: (1) each role is routed only to its own dashboard, and (2) `auth.require_permission()` is checked server-side before every sensitive action. Denied attempts are written to the audit log as `access_denied`.

### C2. All three identifiers are anonymized for the doctor (diagnosis by generalization)
- **Spec:** "Implement data masking for sensitive identifiers (**names, contacts, diagnoses**)" (1.ii) and "Doctor: access to **anonymized data only**" (1.iii.b).
- **We did:** each identifier gets the anonymization technique suited to it:

| Identifier | Technique | Doctor sees | Example |
|---|---|---|---|
| Name | Pseudonymization | `anonymized_name` | Sara Malik → `ANON_1002` |
| Contact | Masking (last 4 digits kept) | `anonymized_contact` | 0321-4564592 → `XXX-XXX-4592` |
| Diagnosis | **Generalization** to a clinical category | `anonymized_diagnosis` | Type 2 Diabetes → `Endocrine & metabolic` |

- The exact diagnosis stays Fernet-encrypted. It can be revealed only by the Admin, one record at a time, with a stated purpose (logged). Roles with no medical need (receptionist, pending records) see `[REDACTED]`.
- **Why generalization:** it is a standard anonymization technique (used in k-anonymity). The doctor gets clinically useful information (e.g. "Respiratory") without the specific condition, so the spec's "anonymized data only" is met literally.
- New column `anonymized_diagnosis` follows the spec's own naming pattern (`anonymized_name`, `anonymized_contact`). Older databases are upgraded automatically on startup (tested).
- *Design history:* an earlier version showed the doctor the exact diagnosis (justified under GDPR Art. 9(2)(h)). It was changed to generalization so the "anonymized data only" requirement holds exactly.

### C2b. Wording matches the spec exactly
- The Admin page is titled **"Integrity Audit Log"** (spec 2.iii) and the button is **"Anonymize Data"** (workflow step 3).

### C2c. "Export them securely" (workflow step 7)
- The audit-log CSV export is **Admin-only**, **logged**, includes the full **hash chain** (so the exported file can be re-verified offline), and shows the file's **SHA-256 checksum**, which is also written to the audit log. A recipient can confirm the file was not altered.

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

- **No personal data inside the log:** log details reference patients only by ID (e.g. "Updated patient #11: fields changed = contact"). Otherwise the audit log would become a second, unencrypted copy of patient data. Verified by an automated test.
- **"View" logging once per session:** Streamlit re-runs the whole script on every click, so naive logging would write dozens of identical "view" rows. Each page/mode is logged the **first time** it is opened in a session (e.g. "Viewed RAW decrypted patient data"); doctor searches are logged whenever the search term changes.

---

## G. Input validation (Integrity, Phase 5), `validation.py`

| Field | Rule | Example rejected |
|---|---|---|
| Name | 2–50 chars; letters, spaces, `.` `'` `-`; must start with a letter | `R2D2`, `<script>` |
| Contact | Only digits, spaces, dashes, optional leading `+`; 10–13 digits | `12345`, `0300-ABC-4567` |
| Diagnosis | 2–200 chars; forbids `< > { } \ ; \`` and control characters | `flu; DROP TABLE patients` |

Whitespace is trimmed and collapsed. All SQL uses parameterized queries (`?` placeholders), so input is never concatenated into SQL. The validation is an additional layer on top of that.

---

## H. Role dashboards (Phase 6)

### H1. Admin
- **Patient Records:** toggle **Anonymized** (default) / **Raw (decrypted)**. Raw mode shows a warning banner and logs "Viewed RAW decrypted patient data".
- **"Anonymize Data"** button (workflow step 3): pseudonymizes pending legacy records and refreshes masks on all records; shows a count and logs it.
- **Manage Records:** add / edit (same forms as the receptionist) + **erase** a patient (needs a confirmation tick; GDPR Art. 17).
- **Integrity Audit Log** (Admin only, spec 2.iii; page title uses the spec's exact name): filter by user / action / date, optional hash columns, **"Verify log integrity"** button, CSV export (always includes hashes so the export can be re-verified offline).
- **Backup & Export** (spec 3.iii), four options, each logged:
  1. Anonymized CSV, safe to share.
  2. Encrypted recovery CSV, exactly as stored (unreadable without `secret.key`); this is the main "backup for recovery".
  3. Raw identifiable CSV, only after ticking an acknowledgement (Admin has "full access to raw data", but exporting it is deliberate and logged).
  4. Full SQLite backup using SQLite's online backup API (consistent even while the app is running).
- Metrics row: total patients, anonymized, pending, log entries today.

### H2. Doctor
- Sees **pseudonym, masked contact, diagnosis category, date added** (see C2). `patient_id` is not shown (data minimization; the pseudonym is enough to refer to a record).
- Records **not yet anonymized are hidden** from the doctor, with a note saying how many are waiting. So a doctor can never see an identity that has not been masked yet.
- Search by pseudonym or diagnosis.

### H3. Receptionist
- Tabs: **Add patient**, **Edit patient**, **Registered records**.
- Add form requires a **patient consent tick** (GDPR Art. 6/7); without it the record is refused.
- Edit form: choose a patient ID and type only the fields to change. **Current values are never pre-filled or displayed.**
- After saving, only "Patient #11 saved securely" is shown; the typed data is not echoed back.
- Automated test confirmed that **no seed name, contact, diagnosis, `ANON_` pseudonym or `XXX-XXX` mask** appears anywhere on the receptionist's screen.

### H4. UX detail
Action buttons such as "Anonymize Data" use Streamlit callbacks, so the metrics at the top update immediately. Success messages survive the page refresh (flash messages).

---

## I. Availability (Phase 7)

| Spec item | Implementation |
|---|---|
| 3.i Responsive | Startup work cached once (`st.cache_resource`); Fernet key loaded once; each DB operation uses a short-lived SQLite connection (SQLite connections must not be shared across Streamlit's threads; opening one is sub-millisecond). |
| 3.ii Error handling | `try/except` around login, DB access and backups; all sqlite errors become `DatabaseError` with a friendly message; a last-resort `except Exception` in the dashboard shows a message instead of a crash page and logs an `error` entry. |
| 3.iii Backup/export | CSV exports + SQLite online backup (Phase 6). |
| 3.iv Footer | 🟢/🔴 DB status (live health probe), **uptime** since server start, **last sync** (time of the last successful DB write, updated automatically inside the DB layer), last backup, page refresh time. Shown on the login page and every dashboard. |

**Extra safeguards**
- **Missing key guard:** if `hospital.db` exists but `secret.key` is missing, the app **refuses to start** with a clear message instead of generating a new key (which would make every record permanently unreadable). Tested: removing the key blocks startup; restoring it recovers.
- **Corrupted value guard:** if a value cannot be decrypted, "Anonymize Data" keeps the existing mask instead of overwriting it with garbage (integrity + availability).

**GitHub note (does not affect the submission):** `hospital.db` is git-ignored because it is useless without `secret.key`; the app creates and seeds a fresh database automatically on first run. Both files **are** included in the submission folder.

---

## J. BONUS features (Phase 8)

| Bonus item (spec) | What we built | Where |
|---|---|---|
| Fernet encryption for reversible anonymization | Name/contact/diagnosis encrypted at rest. Admin can **decrypt one record** after choosing a **purpose**; the result is shown once and not kept in the session; logged as `decrypt` with the purpose. | Admin → Patient Records → "Decrypt & reveal a single record" |
| Real-time activity graphs | KPI tiles (actions today, logins, security events, active users) + 3 charts: **actions per day stacked by role**, actions by type, actions by user. **Live refresh every 5 s** (`st.fragment(run_every=5)`), toggle to pause; hover tooltips; table view. | Admin → 📊 Analytics |
| User consent banner | Privacy notice (purpose, need-to-know access, encryption, logging, retention, staff duty) shown after login; **dashboard blocked** until "I accept"; "Decline" logs the user out. Stored per user and **policy version** (bumping the version forces re-consent) and logged. | After login (all roles) |
| Data retention timer | **Live countdown ticking every second** to the next record expiry; per-record days-left progress bar and status (🔴 Expired / 🟠 Expiring soon / 🟢 Active, icon + text, not colour alone); warning banner on the admin dashboard; **purge** with confirmation, logged with record IDs; configurable retention period for new records (logged). | Admin → 🧾 GDPR & Retention |

**Extras beyond the bonus list**
- **Purpose of access ("why"):** the scenario requires audit trails of *who* accesses *what* and *why*. Raw (decrypted) view, single-record decryption and subject-access exports all require choosing a purpose from a fixed list, and the purpose is written to the audit log.
- **Subject access request (Art. 15):** one-click JSON export of everything held about a patient, plus purpose, legal basis, retention date and recipients. Two-step ("Prepare export" → "Download") so it is logged exactly once.
- **Staff consent records (Art. 7(1)):** table of who accepted which policy version and when.
- **Charts:** colour-blind-safe palette validated with an automated checker (adjacent CVD ΔE ≥ 11 in light and dark mode); each role keeps a fixed colour.
- **Session safety for live sections:** auto-refreshing parts check the inactivity timeout and trigger a logout, so live charts never keep a stale session alive.

---

## K. Dashboard design (Phase 9)

The interface is designed for **trust**: colour means status, and every safeguard is visible. Design language: Apple system design, adapted from the author's own Astera Studio project.

| Element | Implementation |
|---|---|
| Tokens | Apple system palette in `.streamlit/config.toml` (light and dark) mirrored as CSS variables in `ui.py` |
| Colour rules | Blue = clickable; green/indigo/red/orange = status only, always **icon + word**, never colour alone; only "failed" is loud |
| Materials | Frosted glass cards lit by a slowly drifting ambient glow; solid under *reduce transparency*, still under *reduce motion* |
| Navigation | Sidebar with role-specific pages (RBAC also at navigation level), selection pill, Phosphor icons (outline → filled when selected) |
| Data display | KPI strip (one panel, hairline dividers), status tiles ("Protection status"), recent-activity list, banners that state a problem once in plain words |
| Icons | Phosphor (MIT), no emojis, text-only buttons |
| Charts | Altair themed to the tokens, validated colour-blind-safe palette, inside cards with a "from the audit log · updated hh:mm:ss" footer |

**Admin information architecture:** the six tabs became sidebar pages. A side benefit: the live analytics (5 s) and retention countdown (1 s) now refresh only while their page is open, not in the background.

**Overview page (new):** KPI strip + "Protection status" tiles: audit-log integrity (live hash-chain check), encryption at rest, anonymization, data retention, backups, staff consent. Plus the latest audit entries. All three CIA properties are visible at a glance.

---

## Z. Testing evidence (for the report; kept as the last section)

| Phase | Automated checks | Result |
|---|---|---|
| 2 (DB + security core) | 24 | All passed |
| 4 (auth, RBAC, lockout, timeout, hash chain, app flow) | 31 | All passed |
| 5 + 6 (validation, three dashboards end to end, no-PII checks, anonymize, erase, backup, log contents) | 53 | All passed |
| 7 + 8 (consent accept/decline, footer, purpose logging, Fernet decrypt, charts, retention timer, purge, policy, SAR, missing-key guard, corrupted-data guard) | 37 | All passed |
| **Regression: all suites re-run after Phase 8** | **145** | **All passed** |
| **Phase 10: committed suite in `tests/`, run against the redesigned app (data layer 33, auth/audit/validation 42, end-to-end 91)** | **166** | **All passed** |

A bug found by these tests: `anonymize_all()` read a column its query did not select (in the corrupted-data fallback). It was fixed before commit.
