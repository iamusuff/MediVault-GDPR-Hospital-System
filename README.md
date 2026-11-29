# MediVault: GDPR-Compliant Hospital Management System

A privacy-first hospital records dashboard built with **Streamlit + SQLite**. It shows how the **CIA Triad** (Confidentiality, Integrity, Availability) and **GDPR** principles apply in a real system.

> 🚧 Work in progress. See [PLAN.md](PLAN.md) for the roadmap.

## Planned features
- **Confidentiality:** salted password hashing, Fernet encryption at rest, data masking (`ANON_1021`, `XXX-XXX-4592`), role-based access control
- **Integrity:** tamper-evident (hash-chained) audit log, immutable log triggers, input validation
- **Availability:** error handling, CSV / DB backups, uptime & last-sync footer
- **GDPR:** consent banner, data retention timer and purge, right to erasure, activity analytics

## Run locally
```bash
python -m venv .venv
.venv\Scripts\activate        # Windows  (source .venv/bin/activate on macOS/Linux)
pip install -r requirements.txt
streamlit run app.py
```

## Demo accounts
| Username | Password | Role |
|---|---|---|
| Umer_admin | admin123 | Admin |
| Dr. Ali | doc123 | Doctor |
| Ahmed_recep | rec123 | Receptionist |
