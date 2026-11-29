"""
report/build_report.py - Build the assignment report (PDF, A4, 3-5 pages).

1. Put your details in report/student.json (copy student.example.json).
2. Run:  python report/build_report.py
   -> report/MediVault_Report.pdf

Needs the dev-only tool Playwright (Chromium renders the HTML to PDF).
"""

import json
import re
import sys
from datetime import date
from html import escape
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
SHOTS = HERE / "screenshots"
OUT_PDF = HERE / "MediVault_Report.pdf"
BUILD = HERE / "_build"
BUILD.mkdir(exist_ok=True)

details_file = HERE / "student.json"
if not details_file.exists():
    details_file = HERE / "student.example.json"
S = json.loads(details_file.read_text(encoding="utf-8"))


def field(key: str, label: str) -> str:
    """Placeholders like [YOUR NAME] are highlighted so they cannot be missed."""
    value = (S.get(key) or "").strip()
    if not value:
        return ""
    cls = "ph" if value.startswith("[") else ""
    return f'<div><span class="k">{label}</span> <span class="{cls}">{escape(value)}</span></div>'


def img(name: str, caption: str, crop: bool = True) -> str:
    style = ' class="crop"' if crop else ""
    return (f'<figure><img{style} src="{(SHOTS / name).as_uri()}" alt="{escape(caption)}">'
            f'<figcaption>{caption}</figcaption></figure>')


video = (S.get("demo_video_link") or "").strip()
video_html = (f'<p><b>Demo video:</b> <a href="{escape(video)}">{escape(video)}</a></p>' if video else "")
today = S.get("submission_date") or date.today().strftime("%d %B %Y")

HTML = f"""<!doctype html><html><head><meta charset="utf-8"><title>MediVault Report</title>
<style>
@page {{ size: A4; margin: 13mm 14mm 13mm 14mm; }}
* {{ box-sizing: border-box; }}
body {{ font-family: -apple-system, 'Segoe UI', Inter, system-ui, sans-serif; font-size: 9.3pt; line-height: 1.42;
        color: #1d1d1f; margin: 0; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
h1 {{ font-size: 20pt; letter-spacing: -0.02em; margin: 0; }}
h2 {{ font-size: 12pt; margin: 9pt 0 4pt; letter-spacing: -0.01em; color: #1d1d1f; border-bottom: 1.2pt solid #e2e2e7; padding-bottom: 2pt; }}
h3 {{ font-size: 10pt; margin: 6pt 0 2pt; }}
p {{ margin: 0 0 5pt; }}
ul {{ margin: 0 0 5pt; padding-left: 13pt; }} li {{ margin: 0 0 1.5pt; }}
.muted {{ color: #636366; }}
.head {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 12pt;
         border-bottom: 2pt solid #0071e3; padding-bottom: 7pt; margin-bottom: 6pt; }}
.head .sub {{ color: #636366; font-size: 10pt; margin-top: 2pt; }}
.meta {{ font-size: 9pt; text-align: right; line-height: 1.55; white-space: nowrap; flex-shrink: 0; }}
.meta .k {{ color: #636366; }}
.ph {{ background: #fff3b0; padding: 0 3pt; border-radius: 2pt; font-weight: 600; }}
table {{ width: 100%; border-collapse: collapse; margin: 3pt 0 6pt; font-size: 8.6pt; table-layout: fixed; }}
th {{ background: #f2f2f7; text-align: left; font-weight: 600; }}
th, td {{ border: 0.6pt solid #d1d1d6; padding: 2.6pt 4pt; vertical-align: top; }}
td.c, th.c {{ text-align: center; }}
.tag {{ display: inline-block; font-size: 7.6pt; font-weight: 700; padding: 0 4pt; border-radius: 3pt; color: #fff; }}
.C {{ background: #0071e3; }} .I {{ background: #1e7f3b; }} .A {{ background: #5856d6; }} .G {{ background: #b25000; }}
figure {{ margin: 0; }}
figure img {{ width: 100%; border: 0.6pt solid #d1d1d6; border-radius: 4pt; display: block; }}
figure img.crop {{ aspect-ratio: 16 / 10; object-fit: cover; object-position: top left; }}
figcaption {{ font-size: 8pt; color: #636366; margin-top: 2pt; }}
.g2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6pt 9pt; margin: 4pt 0 6pt; }}
.g3 {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 6pt 8pt; margin: 4pt 0 6pt; }}
.diagram img {{ border: none; }}
.break {{ break-before: page; }}
.box {{ background: #f2f2f7; border-radius: 5pt; padding: 5pt 7pt; margin: 3pt 0 6pt; }}
code {{ font-family: Consolas, 'SF Mono', monospace; font-size: 8.4pt; background: #f2f2f7; padding: 0 2pt; border-radius: 2pt; }}
</style></head><body>

<!-- ================= PAGE 1 ================= -->
<div class="head">
  <div>
    <h1>MediVault: GDPR-Compliant Mini Hospital Management System</h1>
    <div class="sub">Information Security (CS-3002) · Assignment 4 · Privacy, Trust &amp; the CIA Triad in Modern Information Systems</div>
  </div>
  <div class="meta">
    {field("name", "Name:")}
    {field("roll_number", "Roll No:")}
    {field("section", "Section:")}
    {field("instructor", "Instructor:")}
    <div><span class="k">Date:</span> {escape(today)}</div>
  </div>
</div>

<h2>1. System overview</h2>
<p>A community hospital is moving from paper to digital records and must process personal data lawfully, fairly and
transparently under <b>GDPR</b>. MediVault is a <b>Streamlit</b> dashboard backed by <b>SQLite</b> that protects patient data
with the <b>CIA triad</b>: identities and medical data are encrypted and masked (<b>Confidentiality</b>), every change is
validated and every action is recorded in a tamper-evident log of <i>who</i> accessed <i>what</i> and <i>why</i>
(<b>Integrity</b>), and the system stays usable through error handling, backups and live health status (<b>Availability</b>).
Three roles use it: <b>Admin</b> (full raw and anonymized access, audit log), <b>Doctor</b> (anonymized data only) and
<b>Receptionist</b> (adds and edits records without seeing any sensitive data).</p>
<p class="muted">Stack: Python 3.11 · Streamlit 1.67 · SQLite · <code>hashlib</code> (PBKDF2) · <code>cryptography</code> (Fernet) ·
pandas · Altair. Demo accounts: <code>Umer_admin/admin123</code>, <code>Dr. Ali/doc123</code>, <code>Ahmed_recep/rec123</code>
(stored only as salted hashes).</p>

<h3>Figure 1: System overview with CIA layers</h3>
<figure class="diagram"><img src="{(HERE / 'diagram_cia_layers.png').as_uri()}" alt="CIA layer diagram"></figure>

<h3>Example workflow (as specified)</h3>
<p>(1) User signs in, credentials are verified against salted hashes and a role is assigned → (2) the role decides the
visible pages and permitted actions (RBAC) → (3) Admin triggers <b>“Anonymize Data”</b> → (4) Doctor views anonymized data →
(5) Receptionist adds/edits records without seeing masked or real data → (6) every action is timestamped in the log →
(7) Admin reviews the <b>Integrity Audit Log</b>, verifies it and exports it securely.</p>

<!-- ================= PAGE 2 ================= -->
<h2 class="break">2. CIA implementation</h2>
<table>
<tr><th style="width:15%">Property</th><th style="width:23%">Mechanism</th><th>How it works (module)</th></tr>
<tr><td rowspan="6"><span class="tag C">C</span> Confidentiality</td>
  <td>Password hashing (<code>hashlib</code>)</td><td>PBKDF2-HMAC-SHA256, 200,000 iterations, random 16-byte salt per user, constant-time compare. No plaintext passwords stored (<code>security.py</code>).</td></tr>
<tr><td>Encryption at rest (Fernet)</td><td>Name, contact and diagnosis stored as Fernet tokens (AES-128-CBC + HMAC). Key in <code>secret.key</code>, apart from the database; a stolen <code>hospital.db</code> is unreadable.</td></tr>
<tr><td>Masking / anonymization</td><td>Name → <code>ANON_1021</code> (pseudonym), contact → <code>XXX-XXX-4592</code>, diagnosis → clinical category (generalization, e.g. Type 2 Diabetes → “Endocrine &amp; metabolic”).</td></tr>
<tr><td>Role-based access control</td><td>Permission matrix in <code>config.py</code>; each role sees only its own pages; <code>auth.require_permission()</code> re-checks server-side before every action; denials are logged.</td></tr>
<tr><td>Authentication</td><td>Login page; generic error messages; account locked for 5 min after 3 failures; auto sign-out after 15 min idle.</td></tr>
<tr><td>Purpose of access</td><td>Raw (decrypted) data, single-record decryption and data-subject exports require choosing a purpose, which is logged (“why”).</td></tr>
<tr><td rowspan="4"><span class="tag I">I</span> Integrity</td>
  <td>Activity logging</td><td>Every action (login, failed login, lockout, view, add, update, anonymize, decrypt, export, backup, purge, erasure, consent, verification) logged with user, role, timestamp and details. Logs store IDs only, never patient data.</td></tr>
<tr><td>Database constraints + validation</td><td><code>CHECK</code> (role, consent), <code>UNIQUE</code>, <code>FOREIGN KEY</code>; form validation (name 2–50 letters, contact 10–13 digits, diagnosis 2–200 chars, injection characters rejected); parameterized SQL.</td></tr>
<tr><td>Append-only log</td><td>SQLite triggers abort any <code>UPDATE</code>/<code>DELETE</code> on <code>logs</code>.</td></tr>
<tr><td>Hash chain + Integrity Audit Log</td><td>Each entry stores SHA-256(previous hash | entry). “Verify now” recomputes the chain and names the exact tampered entry. Admin-only page with filters and a checksummed CSV export.</td></tr>
<tr><td rowspan="4"><span class="tag A">A</span> Availability</td>
  <td>Error handling</td><td><code>try/except</code> around logins and all DB calls; sqlite errors become friendly <code>DatabaseError</code> messages; last-resort handler logs an <code>error</code> entry instead of crashing.</td></tr>
<tr><td>Backup / export for recovery</td><td>SQLite online backup (consistent while running) + CSV downloads: anonymized, encrypted recovery copy, raw (acknowledgement required), audit log.</td></tr>
<tr><td>Uptime / last sync footer</td><td>Every page shows DB status, system uptime, last synchronization (last DB write), last backup.</td></tr>
<tr><td>Resilience</td><td>Refuses to start if the key is missing (no silent new key); corrupted values never overwrite good masks; cached startup keeps pages responsive.</td></tr>
</table>

<h3>Role access (data minimization)</h3>
<table>
<tr><th style="width:52%">Permission</th><th class="c">Admin</th><th class="c">Doctor</th><th class="c">Receptionist</th></tr>
<tr><td>Raw (decrypted) data, single-record decryption (with purpose)</td><td class="c">yes</td><td class="c">–</td><td class="c">–</td></tr>
<tr><td>Anonymized data (pseudonym, masked contact, diagnosis category)</td><td class="c">yes</td><td class="c">yes</td><td class="c">–</td></tr>
<tr><td>Add / edit patient records (existing values never shown)</td><td class="c">yes</td><td class="c">–</td><td class="c">yes</td></tr>
<tr><td>Anonymize Data, erase, purge, Integrity Audit Log, exports, analytics</td><td class="c">yes</td><td class="c">–</td><td class="c">–</td></tr>
<tr><td>Sees on screen</td><td class="c">everything</td><td class="c">anonymized only</td><td class="c">IDs, dates, consent</td></tr>
</table>

<!-- ================= PAGE 3 ================= -->
<h2 class="break">3. Screenshots</h2>
<div class="g2">
{img("01_login.png", "Fig. 2: Login page (salted-hash authentication, lockout)")}
{img("02_consent.png", "Fig. 3: User consent banner, the dashboard is blocked until accepted (bonus)")}
{img("08_anonymization_before.png", "Fig. 4: Before “Anonymize Data”: migrated records still pending")}
{img("09_anonymization_after.png", "Fig. 5: After: ANON_1001, XXX-XXX-4567, diagnosis category")}
{img("10_raw_with_purpose.png", "Fig. 6: Admin raw view, shown only after a purpose is chosen and logged")}
{img("12_integrity_audit_log.png", "Fig. 7: Integrity Audit Log (Admin only): chain verified, filters, secure export")}
</div>
{img("11_decrypt_single_record.png", "Fig. 8: Reversible anonymization (bonus): Fernet decryption of one record for a stated purpose", crop=False)}

<!-- ================= PAGE 4 ================= -->
<div class="g2 break">
{img("18_doctor_after_anonymization.png", "Fig. 9: Doctor: anonymized data only")}
{img("03_receptionist_register_filled.png", "Fig. 10: Receptionist adds a record (consent required; nothing displayed back)")}
{img("13_analytics.png", "Fig. 11: Real-time activity graphs, refresh every 5 s (bonus)")}
{img("14_gdpr_retention.png", "Fig. 12: Data retention timer (live countdown) and purge (bonus)")}
{img("07_admin_overview.png", "Fig. 13: Overview: protection status of every safeguard")}
{img("15_backup_export.png", "Fig. 14: Backup &amp; export for recovery; footer shows uptime / last sync")}
</div>

<!-- ================= PAGE 5 ================= -->
<h2 class="break">4. GDPR alignment</h2>
<table>
<tr><th style="width:27%">GDPR requirement</th><th>How MediVault meets it</th></tr>
<tr><td>Art. 5(1)(a) lawfulness, fairness, transparency</td><td>Privacy notice and consent banner for staff; patient consent required to register a record; purpose of every sensitive access recorded.</td></tr>
<tr><td>Art. 5(1)(b–c) purpose limitation, data minimization</td><td>Each role sees the minimum it needs; doctor gets anonymized data only; receptionist sees none; audit log stores IDs, never patient data.</td></tr>
<tr><td>Art. 5(1)(e) storage limitation</td><td>Retention date per record, live countdown, expiry warnings and a confirmed, logged purge; configurable retention policy.</td></tr>
<tr><td>Art. 5(1)(f), Art. 32 security of processing</td><td>Fernet encryption at rest, hashed passwords, RBAC, lockout, session timeout, tamper-evident logging, backups.</td></tr>
<tr><td>Art. 4(5) pseudonymization, Art. 25 by design</td><td>New records are pseudonymized automatically on save; masked by default; raw data needs a stated purpose.</td></tr>
<tr><td>Art. 5(2) accountability, Art. 30 records</td><td>Hash-chained audit log of who did what, when and why; staff consent records per policy version.</td></tr>
<tr><td>Art. 6/7 consent, Art. 15 access, Art. 17 erasure</td><td>Consent captured and stored; one-click subject-access JSON export; right-to-erasure with confirmation, logged.</td></tr>
</table>

<h2>5. Bonus features (all four implemented)</h2>
<ul>
<li><b>Fernet reversible anonymization:</b> data encrypted at rest; an Admin can decrypt one record after giving a purpose (shown once, logged).</li>
<li><b>Real-time activity graphs:</b> actions per day by role, by type and by user, plus KPIs, refreshing every 5 s; colour-blind-safe palette.</li>
<li><b>Data retention timer:</b> live countdown to the next expiry, per-record time remaining, purge of expired records.</li>
<li><b>User consent banner:</b> privacy notice after login; access blocked until accepted; declining signs out; stored per policy version.</li>
</ul>

<h2>6. Link to the lecture (“Privacy Past and Present”, RSA Conference 2024)</h2>
<p>The lecture traces privacy from Warren and Brandeis’ <i>“right to be let alone”</i> (1890) to today’s view of privacy as
<b>“trust, transparency and choices”</b>, and the right under GDPR/CCPA to know what is collected and to control its use.
MediVault turns these into features: <b>transparency</b> (privacy notice, visible protection status, logged purposes),
<b>choice</b> (consent), and <b>trust</b> (a log that cannot be silently changed). It also follows the talk’s
<i>future-proofing strategies</i>: a <b>lean-data approach</b> (minimization per role, retention purge), <b>GDPR as the baseline</b>,
<b>automated data-subject requests</b> (access export, erasure), <b>real-time compliance dashboards</b> (Overview, Analytics) and
<b>automated incident reporting</b> (failed logins, lockouts and access denials surfaced as security events).</p>

<h2>7. Design decisions and testing</h2>
<ul>
<li><b>Passwords hashed:</b> the suggested <code>users</code> table shows a plaintext <code>password</code> column; MediVault stores <code>password_hash</code> + <code>salt</code> instead (same logins), as the spec’s own hashlib requirement implies.</li>
<li><b>Schema:</b> every suggested column is kept with its name; additions (<code>anonymized_diagnosis</code>, <code>retention_until</code>, <code>consent_given</code>, hash-chain columns) support the bonus and integrity features.</li>
<li><b>Seed data</b> represents migrated paper records awaiting anonymization, which demonstrates workflow step 3; all patients are fictional.</li>
<li><b>Testing:</b> 166 automated checks in <code>tests/</code> pass (data layer, auth/audit/validation, end-to-end across all three roles), plus the executed notebook <code>Assignment4.ipynb</code> (step-by-step walkthrough).</li>
</ul>
<div class="box"><b>Run:</b> <code>pip install -r requirements.txt</code> then <code>streamlit run app.py</code>. The database and key are created on first run;
the submitted <code>hospital.db</code> and <code>secret.key</code> belong together.</div>
{video_html}
</body></html>"""

html_path = BUILD / "report.html"
html_path.write_text(HTML, encoding="utf-8")
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    page.goto(html_path.as_uri())
    page.wait_for_load_state("networkidle")
    page.pdf(path=str(OUT_PDF), format="A4", print_background=True, prefer_css_page_size=True)
    browser.close()
pages = len(re.findall(rb"/Type\s*/Page[^s]", OUT_PDF.read_bytes()))
print(f"wrote {OUT_PDF} ({pages} pages)")
if not 3 <= pages <= 5:
    print("WARNING: the assignment asks for 3 to 5 pages", file=sys.stderr)
