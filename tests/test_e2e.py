"""Phase 10: end-to-end test of the redesigned app, all three roles, every page."""
import sys, os, tempfile, json, sqlite3, re
from html import escape
from datetime import datetime, timedelta
from pathlib import Path
ROOT = str(Path(__file__).resolve().parents[1])
sys.path.insert(0, ROOT); os.chdir(ROOT)
import config
tmp = Path(tempfile.mkdtemp())
config.DB_PATH = tmp / "t.db"; config.KEY_PATH = tmp / "t.key"; config.BACKUP_DIR = tmp / "bk"
import streamlit as st
import database as db, audit, gdpr, auth
from streamlit.testing.v1 import AppTest
APP = os.path.join(ROOT, "app.py")
N = {"pass": 0}

def check(c, m):
    print(("PASS " if c else "FAIL ") + m)
    if not c: sys.exit(1)
    N["pass"] += 1

def new_app():
    return AppTest.from_file(APP, default_timeout=60).run()

def login(u, p, accept=True):
    at = new_app()
    at.text_input[0].input(u); at.text_input[1].input(p); at.button[0].click().run()
    if accept and any(b.key == "consent_accept" for b in at.button):
        at.button(key="consent_accept").click().run()
    check(not at.exception, f"{u}: signed in without exceptions")
    return at

def go(at, page):
    at.sidebar.radio(key="nav").set_value(page).run()  # value is the raw option (icon is only formatting)
    check(not at.exception and not at.error, f"page '{page}' renders cleanly")
    return at

def html(at):
    return "\n".join(str(m.value) for m in at.markdown)

def all_text(at):
    parts = [html(at)]
    for coll in (at.caption, at.info, at.success, at.warning, at.error):
        parts += [str(e.value) for e in coll]
    parts += [e.value.to_string() for e in at.dataframe]
    parts += [str(o) for sb in at.selectbox for o in sb.options]
    return "\n".join(parts)

def kpi(at, label):
    m = re.search(r'<dt>' + re.escape(escape(label)) + r'(?:<span.*?</span>)?</dt><dd class="v">(.*?)</dd>', html(at))
    return m.group(1) if m else None

def nav_options(at):
    return [re.sub(r"^:material/[a-z_]+: ", "", str(o)) for o in at.sidebar.radio(key="nav").options]

def actions():
    return [(l["action"], l["details"] or "") for l in audit.get_logs()]

SEED_PII = [n for n, *_ in db.SEED_PATIENTS] + [c for _, c, *_ in db.SEED_PATIENTS] + [d for *_, d, _ in db.SEED_PATIENTS]

# ================= Login, lockout, footer =================
at = new_app()
check("Database online" in html(at) and "Uptime" in html(at) and "Last sync" in html(at), "footer: DB status, uptime, last sync")
for i in range(3):
    at.text_input[0].input("Ahmed_recep"); at.text_input[1].input("bad"); at.button[0].click().run()
check(any("locked" in e.value.lower() for e in at.error), "3 wrong passwords lock the account (UI)")
db.set_login_state(db.get_user_by_username("Ahmed_recep")["user_id"], 0, None)

# ================= Consent banner =================
at = new_app()
at.text_input[0].input("Dr. Ali"); at.text_input[1].input("doc123"); at.button[0].click().run()
check(any(b.key == "consent_accept" for b in at.button) and at.sidebar.radio == [] if hasattr(at.sidebar, "radio") else True,
      "consent banner blocks navigation")
at.button(key="consent_decline").click().run()
check("user" not in at.session_state and "privacy notice" in html(at), "declining signs the user out")

# ================= RBAC navigation =================
doc = login("Dr. Ali", "doc123")
check(nav_options(doc) == ["Patient records"], "doctor sees exactly 1 page")
check(kpi(doc, "Records available") == "0" and kpi(doc, "Awaiting anonymization") == "10",
      "doctor: 0 visible before anonymization, 10 hidden")
rec = login("Ahmed_recep", "rec123")
check(nav_options(rec) == ["Register patient", "Update record", "Registered records"],
      "receptionist sees exactly 3 pages")
adm = login("Umer_admin", "admin123")
check(len(nav_options(adm)) == 7, "admin sees 7 pages")
for usr, perm in [({"user_id": 2, "role": "doctor"}, "view_raw"), ({"user_id": 3, "role": "receptionist"}, "view_audit_log"),
                  ({"user_id": 3, "role": "receptionist"}, "view_anonymized"), ({"user_id": 2, "role": "doctor"}, "export_data")]:
    try: auth.require_permission(usr, perm); check(False, perm)
    except auth.AccessDenied: check(True, f"server-side RBAC denies {usr['role']} -> {perm}")

# ================= Receptionist =================
for page in ["Register patient", "Update record", "Registered records"]:
    go(rec, page)
    txt = all_text(rec)
    leaks = [p for p in SEED_PII if p in txt] + [x for x in ("ANON_", "XXX-XXX") if x in txt]
    check(not leaks, f"receptionist '{page}': no real or masked PII ({leaks})")
go(rec, "Register patient")
rec.text_input(key="add_name").input("R2D2"); rec.text_input(key="add_contact").input("123")
rec.text_area(key="add_diag").input("x"); rec.button(key="add_submit").click().run()
check(len(rec.error) >= 3, "invalid input rejected with 3 messages")
rec.text_input(key="add_name").input("Test Person"); rec.text_input(key="add_contact").input("0300-0000999")
rec.text_area(key="add_diag").input("Seasonal flu"); rec.button(key="add_submit").click().run()
check(any("consent" in e.value.lower() for e in rec.error), "patient consent is mandatory")
rec.text_input(key="add_name").input("Test Person"); rec.text_input(key="add_contact").input("0300-0000999")
rec.text_area(key="add_diag").input("Seasonal flu"); rec.checkbox(key="add_consent").check(); rec.button(key="add_submit").click().run()
check(any("#11 saved" in s.value for s in rec.success) and "Test Person" not in all_text(rec), "patient #11 saved, data not echoed")
go(rec, "Update record")
rec.selectbox(key="edit_id").select(11); rec.button(key="edit_submit").click().run()
check(any("Nothing to update" in w.value for w in rec.warning), "empty update warns")
rec.selectbox(key="edit_id").select(11); rec.text_input(key="edit_contact").input("0311-1112222"); rec.button(key="edit_submit").click().run()
check(any("#11 updated (contact)" in s.value for s in rec.success), "contact of #11 updated")
go(rec, "Registered records")
check(kpi(rec, "Registered records") == "11", "receptionist KPI shows 11 records")
check(list(rec.dataframe[0].value.columns) == ["Patient ID", "Date added", "Last modified", "Consent recorded"], "metadata-only columns")

# ================= Admin =================
go(adm, "Overview")
check(kpi(adm, "Patients") == "11" and kpi(adm, "Awaiting anonymization") == "10", "overview KPIs: 11 patients, 10 pending")
check("Audit log integrity" in html(adm) and "Verified" in html(adm) and "2 expired" in html(adm), "protection status tiles")
check("past their retention date" in html(adm), "expired-records banner on overview")
go(adm, "Patient records")
check("Hamza Khan" not in all_text(adm), "default view is anonymized")
adm.segmented_control(key="view_mode").set_value("Raw (decrypted)").run()
check(not adm.dataframe and "State why you need identifiable data" in html(adm), "raw view requires a purpose first")
adm.selectbox(key="raw_purpose").select("Ongoing patient treatment").run()
raw = adm.dataframe[0].value
check("Hamza Khan" in raw["Name"].values and "0311-1112222" in raw["Contact"].values, "raw view decrypts (Fernet)")
check(any(a == "view" and "purpose: Ongoing patient treatment" in d for a, d in actions()), "raw access purpose logged")
adm.segmented_control(key="view_mode").set_value("Anonymized").run()
adm.button(key="anonymize_btn").click().run()
check(any("10 new record" in s.value for s in adm.success) and "not anonymized yet" not in html(adm), "Anonymize data: 10 records pseudonymized")
anon = adm.dataframe[0].value
check(anon["Pseudonym"].iloc[1] == "ANON_1002" and anon["Contact"].iloc[1] == "XXX-XXX-4592", "mask format ANON_1002 / XXX-XXX-4592")
adm.selectbox(key="decrypt_id").select(3); adm.selectbox(key="decrypt_purpose").select("Internal audit / incident investigation").run()
adm.button(key="decrypt_btn").click().run()
check(any("Bilal Hussain" in s.value for s in adm.success), "single-record Fernet decryption")
adm.run()
check(not any("Bilal Hussain" in s.value for s in adm.success), "decrypted value not kept on screen")
go(adm, "Integrity Audit Log")
check("Chain intact" in html(adm), "audit log shows chain-intact badge")
adm.button(key="verify_btn").click().run()
check(any("Log intact" in s.value for s in adm.success), "Verify now passes")
check(any("File SHA-256" in cap.value for cap in adm.caption), "secure export shows SHA-256 checksum")
check(list(adm.dataframe[0].value.columns)[:2] == ["log_id", "timestamp"], "audit table rendered")
go(adm, "Analytics")
check(kpi(adm, "Actions today") is not None and len(adm.get("vega_lite_chart")) == 3, "analytics: KPIs + 3 charts")
go(adm, "Backup & export")
adm.button(key="backup_btn").click().run()
check(any("Backup created" in s.value for s in adm.success), "database backup created")

doc = login("Dr. Ali", "doc123", accept=False)
df = doc.dataframe[0].value
check(len(df) == 11 and "Hamza Khan" not in df.to_string() and "Respiratory" in df["Diagnosis category"].values,
      "doctor: 11 anonymized records, no names")
check(not any(d in df.to_string() for *_, d, _ in db.SEED_PATIENTS), "doctor never sees an exact diagnosis (generalized)")
check(not any(c in df.to_string() for _, c, *_ in db.SEED_PATIENTS), "doctor never sees a real contact")
doc.text_input(key="doctor_search").input("neurological").run()
check(len(doc.dataframe[0].value) == 1, "doctor search by category works")

adm = login("Umer_admin", "admin123", accept=False)
go(adm, "Manage records")
adm.selectbox(key="del_id").select(11); adm.button(key="del_submit").click().run()
check(any("confirmation" in e.value for e in adm.error), "erasure needs confirmation")
adm.selectbox(key="del_id").select(11); adm.checkbox(key="del_confirm").check(); adm.button(key="del_submit").click().run()
check(db.get_patient(11) is None, "right to erasure removes #11")
go(adm, "GDPR & retention")
check(kpi(adm, "Expired, awaiting purge") == "2" and "Next expiry" in html(adm), "retention timer: 2 expired + countdown")
check(adm.button(key="purge_btn").disabled, "purge disabled until confirmed")
adm.checkbox(key="purge_confirm").check().run(); adm.button(key="purge_btn").click().run()
check(len(db.get_patients()) == 8, "purge removes 2 expired records")
adm.number_input(key="retention_days_input").set_value(180).run(); adm.button(key="retention_save").click().run()
check(gdpr.get_retention_days() == 180, "retention policy set to 180 days")
adm.selectbox(key="sar_patient").select(4); adm.button(key="sar_prepare").click().run()
payload = json.loads(adm.session_state["sar_file"][1])
check(payload["patient"]["name"] == "Ayesha Siddiqui", "subject access export (Art. 15)")

rec = login("Ahmed_recep", "rec123", accept=False)
rec.text_input(key="add_name").input("New Person"); rec.text_input(key="add_contact").input("0300-1112223")
rec.text_area(key="add_diag").input("Checkup"); rec.checkbox(key="add_consent").check(); rec.button(key="add_submit").click().run()
days = gdpr.retention_info(db.get_patients()[-1]["retention_until"])["days_left"]
check(179 < days <= 180, "new record follows the 180-day policy")

# ================= Session timeout =================
rec.session_state["last_activity"] = datetime.now() - timedelta(minutes=config.SESSION_TIMEOUT_MINUTES + 1)
rec.run()
check("user" not in rec.session_state and "expired" in html(rec), "inactivity timeout signs out")

# ================= Audit log content =================
acts = {a for a, _ in actions()}
for a in ("login", "login_failed", "account_locked", "consent", "view", "add", "update", "anonymize", "decrypt",
          "verify_log", "backup", "delete", "purge", "export", "session_timeout"):
    check(a in acts, f"logged: {a}")
details = " ".join(d for _, d in actions())
check(not any(p in details for p in SEED_PII + ["Test Person", "0300-0000999", "New Person"]), "audit log holds no patient PII")
check(audit.verify_chain()[0], "hash chain valid after the whole run")

# ================= Availability guards =================
con = sqlite3.connect(config.DB_PATH); con.execute("UPDATE patients SET contact='broken' WHERE patient_id=5"); con.commit(); con.close()
before = db.get_patient(5)["anonymized_contact"]; db.anonymize_all()
check(db.get_patient(5)["anonymized_contact"] == before, "corrupted value never overwrites a good mask")
key = config.KEY_PATH.read_bytes(); config.KEY_PATH.unlink(); st.cache_resource.clear()
at = new_app()
check(any("secret.key" in e.value for e in at.error), "missing key: refuses to start")
config.KEY_PATH.write_bytes(key); st.cache_resource.clear()
check(not new_app().exception, "recovers when key restored")
print(f"ALL E2E TESTS PASSED ({N['pass']} checks)")
