# Demo video script (about 3 minutes)

Keep this open beside the browser. **Do** = what to click. **Say** = what to say, in your own words; it doesn't have to be word-for-word.
Speak calmly; pauses are fine. If you make a mistake, keep going or restart the take: a fresh start takes 10 seconds.

Before every take: stop the app (Ctrl+C) and start it again with `powershell -ExecutionPolicy Bypass -File tools\start_demo.ps1`.
That resets everything, so each take starts at the login page with un-anonymized records.

---

### Scene 1: Introduction (0:00–0:15), login page
**Say:** "This is MediVault, a GDPR-compliant mini hospital management system built with Python, Streamlit and SQLite.
It implements the CIA triad (confidentiality, integrity and availability) for three roles: admin, doctor and receptionist."

### Scene 2: Login security and consent (0:15–0:35)
**Do:** Username `Ahmed_recep`, password `wrong`, click **Sign in**.
**Say:** "Passwords are stored only as salted PBKDF2 hashes. A wrong password is rejected, and after three attempts the account locks for five minutes."
**Do:** Type the correct password `rec123`, **Sign in**.
**Say:** "Before anyone can use the system, they must accept the privacy notice. That's the GDPR consent banner. Declining signs you out."
**Do:** Click **I accept**.

### Scene 3: Receptionist (0:35–1:00)
**Do:** Fill in: Full name `Imran Sheikh`, contact `0302-7654321`, diagnosis `Bronchitis`. Tick the consent box. Click **Save patient**.
**Say:** "The receptionist can add and edit patients but never sees sensitive data. The record is encrypted with Fernet the moment it's saved. Notice that nothing is shown back."
**Do:** Click **Registered records** in the sidebar.
**Say:** "Even the list shows only IDs, dates and consent status: no names, contacts or diagnoses, not even masked ones."
**Do:** Click **Sign out**.

### Scene 4: Doctor before anonymization (1:00–1:12)
**Do:** Sign in as `Dr. Ali` / `doc123`, click **I accept**.
**Say:** "The doctor gets anonymized data only. The ten records migrated from paper aren't anonymized yet, so they're hidden from the doctor."
**Do:** **Sign out**.

### Scene 5: Admin, anonymization (1:12–1:45)
**Do:** Sign in as `Umer_admin` / `admin123`, **I accept**.
**Say:** "The admin overview shows the status of every safeguard: audit-log integrity, encryption, anonymization, retention and backups."
**Do:** Click **Patient records**, then **Anonymize Data**.
**Say:** "Anonymize Data pseudonymizes names to ANON numbers, masks contacts to the last four digits, and generalizes diagnoses into categories. The real values stay encrypted."
**Do:** Click **Raw (decrypted)**, choose the purpose **Ongoing patient treatment**.
**Say:** "Only the admin can see raw data, and only after stating a purpose, which goes into the audit log: who accessed what, and why."

### Scene 6: Reversible decryption (1:45–2:00)
**Do:** Click **Anonymized**, scroll to **Reveal a single record**, pick a purpose, click **Decrypt**.
**Say:** "Fernet encryption is reversible, so one record can be revealed for a stated purpose. It's shown once and logged."

### Scene 7: Integrity Audit Log (2:00–2:25)
**Do:** Click **Integrity Audit Log**, then **Verify now**.
**Say:** "Every action is logged with the user, role, timestamp and details. The log is append-only, because database triggers block edits and deletes, and it's hash-chained with SHA-256, so any tampering is detected at the exact entry. The admin can export it securely with a checksum."

### Scene 8: Bonus features (2:25–2:45)
**Do:** Click **Analytics**.
**Say:** "Real-time activity graphs, refreshing every five seconds."
**Do:** Click **GDPR & retention**.
**Say:** "And a data retention timer: each record has a retention date, there's a live countdown, and expired records can be purged, as GDPR storage limitation requires."

### Scene 9: Availability and close (2:45–3:00)
**Do:** Click **Backup & export**, then **Create backup**. Point at the footer.
**Say:** "For availability: database backups and CSV exports for recovery, error handling throughout, and the footer shows database status, uptime and last sync.
That's MediVault: confidentiality, integrity and availability, built around GDPR. Thank you."
**Do:** Stop recording.
