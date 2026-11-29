# MediVault

**A GDPR-compliant mini hospital management system built on the CIA triad.**
Streamlit · SQLite · PBKDF2 · Fernet · tamper-evident audit log

![Admin overview](report/screenshots/07_admin_overview.png)

A community hospital is moving from paper records to a digital system. MediVault keeps patient data **confidential**
(hashed passwords, encryption at rest, role-based masking), **trustworthy** (validated changes and an audit log that
cannot be silently altered) and **available** (error handling, backups, live health status), while following GDPR
principles such as consent, data minimization, storage limitation and the rights of access and erasure.

*Built for Information Security (CS-3002), Assignment 4: "Privacy, Trust & the CIA Triad in Modern Information Systems".*

---

## What it does

| | |
|---|---|
| **Confidentiality** | Salted PBKDF2-SHA256 password hashes · Fernet encryption of name, contact and diagnosis · pseudonymization (`ANON_1021`), contact masking (`XXX-XXX-4592`) and diagnosis generalization · role-based access (navigation **and** server-side checks) · account lockout · session timeout · a stated purpose before any identifiable data is shown |
| **Integrity** | Input validation · `CHECK` / `UNIQUE` / `FOREIGN KEY` constraints · append-only audit log (triggers block `UPDATE`/`DELETE`) · SHA-256 hash chain that pinpoints any tampered entry · checksummed log export |
| **Availability** | Friendly error handling everywhere · SQLite online backups and CSV exports · footer with database status, uptime and last sync · refuses to start without its encryption key instead of silently losing data |
| **GDPR** | Staff consent banner · patient consent on registration · data retention timer with purge · subject access export (Art. 15) · right to erasure (Art. 17) · audit log with no personal data in it |

### Three roles, three views of the same data

| Role | Sees | Can do |
|---|---|---|
| **Admin** | Raw (after stating a purpose) and anonymized data | Anonymize Data, decrypt one record, manage records, Integrity Audit Log, analytics, GDPR & retention, backups and exports |
| **Doctor** | Anonymized data only: pseudonym, masked contact, diagnosis category | Search records |
| **Receptionist** | No personal data at all, real or masked | Register and update patients |

| Anonymized (default) | Doctor | Integrity Audit Log |
|---|---|---|
| ![Anonymized records](report/screenshots/09_anonymization_after.png) | ![Doctor view](report/screenshots/18_doctor_after_anonymization.png) | ![Integrity Audit Log](report/screenshots/12_integrity_audit_log.png) |

| Real-time analytics | Data retention timer | Dark mode |
|---|---|---|
| ![Analytics](report/screenshots/13_analytics.png) | ![GDPR & retention](report/screenshots/14_gdpr_retention.png) | ![Dark mode](report/screenshots/19_dark_overview.png) |

---

## Run it

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

The database (`hospital.db`) and encryption key (`secret.key`) are created and seeded on first run.

| Username | Password | Role |
|---|---|---|
| `Umer_admin` | `admin123` | Admin |
| `Dr. Ali` | `doc123` | Doctor |
| `Ahmed_recep` | `rec123` | Receptionist |

These are demo accounts. Passwords are stored only as salted hashes, and all patients are fictional.

**Try this:** sign in as the doctor (nothing is visible yet), then as the admin. Open *Patient records*, click
**Anonymize Data**, and sign in as the doctor again. Then open *Integrity Audit Log* and click **Verify now**.

## Project structure

```
app.py               entry point: startup, login, consent, role navigation, footer
config.py            roles and permission matrix, security and GDPR settings
security.py          password hashing, Fernet, masking / pseudonymization / generalization
database.py          SQLite schema, constraints, triggers, seed data, CRUD, backups
auth.py              authentication, lockout, RBAC guard
audit.py             hash-chained audit log and verification
validation.py        input validation
gdpr.py              retention, purge, decryption with purpose, subject access export
ui.py · icons.py     design system (tokens, glass cards, KPI strip, badges) and Phosphor icons
components.py        consent banner, footer
views/               admin, doctor, receptionist, analytics and GDPR pages
tests/               166 automated checks
Assignment4.ipynb    step-by-step walkthrough of every mechanism, executed
report/              report builder, CIA diagram, screenshots, implementation notes
tools/               screenshot and diagram scripts (Playwright)
```

## Tests

```bash
python tests/test_data_layer.py               # schema, constraints, triggers, encryption, masking, migration
python tests/test_auth_audit_validation.py    # login, lockout, RBAC, hash chain + tamper detection, validation
python tests/test_e2e.py                      # the real app, all three roles, every page
```

All tests use a temporary database. The end-to-end suite checks, among other things, that no seeded name, contact
or diagnosis ever appears on the receptionist's screens, and that the audit log never contains patient data.

## Design

The interface follows Apple's system design language, adapted from my earlier project
[Astera Studio](https://github.com/iamusuff/astera-studio). It uses system colours in light and dark mode, frosted
glass cards over a slowly drifting ambient glow, and colour only where it means something: status is always shown as
an icon plus a word. Icons are from [Phosphor](https://phosphoricons.com) (MIT, see `THIRD_PARTY_NOTICES.md`).
Design decisions and every deviation from the assignment brief are documented in
[`report/IMPLEMENTATION_NOTES.md`](report/IMPLEMENTATION_NOTES.md).
