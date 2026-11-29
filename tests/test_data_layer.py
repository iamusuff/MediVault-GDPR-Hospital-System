"""Data layer + security core: schema, constraints, triggers, encryption, masking, backup."""
import sys, tempfile, sqlite3
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config
tmp = Path(tempfile.mkdtemp())
config.DB_PATH = tmp / "test.db"; config.KEY_PATH = tmp / "test.key"; config.BACKUP_DIR = tmp / "bk"
import database as db, security as sec

def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: sys.exit(1)

db.init_db(); db.init_db()  # idempotent
check(len(db.get_all_users()) == 3, "3 seed users")
u = db.get_user_by_username("Dr. Ali")
check(u["role"] == "doctor" and "doc123" not in u["password_hash"], "doctor stored hashed")
check(sec.verify_password("doc123", u["salt"], u["password_hash"]), "correct password verifies")
check(not sec.verify_password("wrong", u["salt"], u["password_hash"]), "wrong password rejected")

pts = db.get_patients()
check(len(pts) == 10, "10 seed patients")
check(pts[1]["name"].startswith("gAAAA") and sec.decrypt(pts[1]["name"]) == "Sara Malik", "name encrypted at rest + decrypts")
check(all(p["anonymized_name"] is None for p in pts), "seed rows pending anonymization")
check(db.anonymize_all() == 10 and db.anonymize_all() == 0, "anonymize_all counts")
p2 = db.get_patient(2)
check(p2["anonymized_name"] == "ANON_1002" and p2["anonymized_contact"] == "XXX-XXX-4592", f"masks {p2['anonymized_name']} {p2['anonymized_contact']}")

pid = db.add_patient("Test Person", "0300-0000999", "Flu", True, u["user_id"])
check(db.get_patient(pid)["anonymized_name"] == f"ANON_{1000+pid}", "new patient auto-pseudonymized")
check(db.update_patient(pid, contact="0311-1112222") == ["contact"], "update changed fields")
check(db.get_patient(pid)["anonymized_contact"] == "XXX-XXX-2222", "contact mask refreshed")
try: db.update_patient(9999, name="X"); check(False, "missing patient")
except db.DatabaseError: check(True, "update missing patient raises DatabaseError")

exp = db.get_expired_patient_ids()
check(len(exp) == 2, f"2 expired by retention ({exp})")
check(db.delete_patients(exp) == 2 and db.delete_patient(pid), "purge + erasure")

# constraints
try:
    with db.db_cursor() as c: c.execute("INSERT INTO users(username,password_hash,salt,role,created_at) VALUES('x','h','s','hacker','t')")
    check(False, "role CHECK")
except db.DatabaseError: check(True, "CHECK constraint rejects invalid role")

# append-only log triggers
with db.db_cursor() as c:
    c.execute("INSERT INTO logs(user_id,role,action,timestamp,details,prev_hash,row_hash) VALUES(1,'admin','test','t','d','0','h1')")
for sql in ("UPDATE logs SET details='tampered'", "DELETE FROM logs"):
    try:
        with db.db_cursor() as c: c.execute(sql)
        check(False, sql)
    except db.DatabaseError as e: check("append-only" in str(e), f"trigger blocks: {sql.split()[0]}")

check(not db.has_consented(1), "no consent initially")
db.record_consent(1); db.record_consent(1)
check(db.has_consented(1), "consent recorded (idempotent)")
db.set_meta("test_key", "x"); check(db.get_meta("test_key") == "x", "meta upsert"); check(db.get_meta("last_sync") is not None, "last_sync auto-recorded")
check(db.health_check(), "health check")
b = db.backup_database()
check(sqlite3.connect(b).execute("SELECT COUNT(*) FROM patients").fetchone()[0] == 8, "backup consistent")
check(sec.safe_decrypt("garbage") == "[DECRYPTION FAILED]", "bad token handled safely")
# diagnosis generalization (anonymization of diagnoses)
for diag, cat in [("Asthma", "Respiratory"), ("Type 2 Diabetes", "Endocrine & metabolic"), ("Hypertension", "Cardiovascular"),
                  ("Dengue fever", "Infectious disease"), ("Fractured left wrist", "Musculoskeletal & injury"),
                  ("Something rare", "General medicine")]:
    check(sec.generalize_diagnosis(diag) == cat, f"generalize '{diag}' -> {cat}")
check(db.get_patient(3)["anonymized_diagnosis"] == "Respiratory", "anonymize_all fills diagnosis category")
# migration: an old database without the new column is upgraded in place
with db.db_cursor() as c: c.execute("ALTER TABLE patients DROP COLUMN anonymized_diagnosis")
db.init_db()
check(db.get_patient(3)["anonymized_diagnosis"] == "Respiratory", "old DB migrated: column added + categories filled")
print("ALL PHASE 2 TESTS PASSED")
