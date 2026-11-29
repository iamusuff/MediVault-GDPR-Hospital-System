"""Authentication, lockout, RBAC, hash-chained audit log + tamper detection, input validation."""
import sys, os, tempfile, sqlite3
from pathlib import Path
from datetime import datetime, timedelta
ROOT = str(Path(__file__).resolve().parents[1])
sys.path.insert(0, ROOT); os.chdir(ROOT)
import config
tmp = Path(tempfile.mkdtemp())
config.DB_PATH = tmp / "t.db"; config.KEY_PATH = tmp / "t.key"; config.BACKUP_DIR = tmp / "bk"
import database as db, audit, auth, validation as v

def check(c, m):
    print(("PASS " if c else "FAIL ") + m)
    if not c: sys.exit(1)

check(db.init_db() is True and db.init_db() is False, "init_db reports seeding once")

u, m = auth.authenticate("Umer_admin", "admin123")
check(u and u["role"] == "admin" and "salt" not in u, "admin login ok, no secrets in session dict")
u, m = auth.authenticate("Dr. Ali", "doc123"); check(u["role"] == "doctor", "doctor login")
u, m = auth.authenticate("Ahmed_recep", "rec123"); check(u["role"] == "receptionist", "receptionist login")
u, m = auth.authenticate("nobody", "x"); check(u is None and m == auth.GENERIC_FAIL, "unknown user generic msg")
u, m = auth.authenticate("", ""); check(u is None, "empty creds rejected")

# lockout
for i in range(2):
    u, m = auth.authenticate("Dr. Ali", "bad"); check(u is None and "left" in m, f"fail {i+1}: {m}")
u, m = auth.authenticate("Dr. Ali", "bad"); check("locked" in m.lower(), f"3rd fail locks: {m}")
u, m = auth.authenticate("Dr. Ali", "doc123"); check(u is None and "locked" in m.lower(), "correct pw blocked while locked")
past = (datetime.now() - timedelta(minutes=1)).strftime(config.TS_FORMAT)
db.set_login_state(db.get_user_by_username("Dr. Ali")["user_id"], 0, past)
u, m = auth.authenticate("Dr. Ali", "doc123"); check(u is not None, "login works after lock expires")

# RBAC
admin = {"user_id": 1, "username": "Umer_admin", "role": "admin"}
doc = {"user_id": 2, "username": "Dr. Ali", "role": "doctor"}
rec = {"user_id": 3, "username": "Ahmed_recep", "role": "receptionist"}
auth.require_permission(admin, "view_audit_log")
for usr, perm in [(doc, "view_raw"), (doc, "add_patient"), (rec, "view_anonymized"), (rec, "view_audit_log")]:
    try: auth.require_permission(usr, perm); check(False, perm)
    except auth.AccessDenied: check(True, f"{usr['role']} denied {perm}")
auth.require_permission(rec, "add_patient"); auth.require_permission(doc, "view_anonymized")
check(True, "allowed permissions pass")

logs = audit.get_logs()
actions = [l["action"] for l in logs]
for a in ("system_init" if False else "login", "login_failed", "account_locked", "login_blocked", "access_denied"):
    check(a in actions, f"logged action '{a}'")
ok, n, bad, why = audit.verify_chain(); check(ok and n == len(logs), f"chain valid ({n} entries)")

# tamper: bypass trigger by dropping it (simulates attacker with file access)
con = sqlite3.connect(config.DB_PATH)
con.execute("DROP TRIGGER logs_block_update")
con.execute("UPDATE logs SET details='innocent' WHERE log_id=3"); con.commit(); con.close()
ok, n, bad, why = audit.verify_chain(); check(not ok and bad == 3, f"tampering detected at #{bad}: {why}")



# ---------------- Phase 5: validation ----------------
check(v.validate_name("  Hamza   Khan ") == ("Hamza Khan", None), "name trimmed/collapsed")
for bad in ["", "A", "R2D2", "<script>", "x" * 60]:
    check(v.validate_name(bad)[1] is not None, f"bad name rejected: {bad[:12]!r}")
for good in ["0300-1234567", "+92 300 1234567", "03001234567"]:
    check(v.validate_contact(good)[1] is None, f"contact ok: {good}")
for bad in ["12345", "0300-ABC-4567", "1" * 14, ""]:
    check(v.validate_contact(bad)[1] is not None, f"bad contact rejected: {bad!r}")
check(v.validate_diagnosis("Asthma")[1] is None, "diagnosis ok")
for bad in ["", "x", "a" * 201, "flu; DROP TABLE patients"]:
    check(v.validate_diagnosis(bad)[1] is not None, f"bad diagnosis rejected: {bad[:15]!r}")
clean, errs = v.validate_patient("", "0311-1112222", "", partial=True)
check(clean == {"name": None, "contact": "0311-1112222", "diagnosis": None} and not errs, "partial validation for edit")

print("ALL AUTH/AUDIT/VALIDATION TESTS PASSED")
