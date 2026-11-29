"""
tools/make_submission.py - Assemble the assignment submission.

    python tools/make_submission.py

Creates  submission/MediVault_Assignment4/  and  submission/MediVault_Assignment4.zip  with:
  source code (.py) + views/ + tests/ + .streamlit/, a FRESH hospital.db with its matching
  secret.key (generated inside the submission folder; your working database is not touched),
  Assignment4.ipynb, the report PDF and supporting docs.
Run `python report/build_report.py` first so the PDF contains your details.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_PARENT = ROOT / "submission"
OUT = OUT_PARENT / "MediVault_Assignment4"

FILES = ["app.py", "config.py", "security.py", "database.py", "auth.py", "audit.py", "validation.py",
         "gdpr.py", "ui.py", "icons.py", "components.py", "requirements.txt", "README.md",
         "THIRD_PARTY_NOTICES.md", "Assignment4.ipynb", ".streamlit/config.toml",
         "report/MediVault_Report.pdf", "report/IMPLEMENTATION_NOTES.md", "report/COMPLIANCE_CHECKLIST.md",
         "report/diagram_cia_layers.png"]
DIRS = ["views", "tests", "report/screenshots"]

warnings = []
details = ROOT / "report" / "student.json"
if not details.exists() or any(str(v).startswith("[") for v in json.loads(details.read_text("utf-8")).values()):
    warnings.append("report/student.json still has placeholders: fill it in, then run `python report/build_report.py`.")
if not (ROOT / "report" / "MediVault_Report.pdf").exists():
    sys.exit("report/MediVault_Report.pdf not found: run `python report/build_report.py` first.")

if OUT.exists():
    shutil.rmtree(OUT)
OUT.mkdir(parents=True)
for f in FILES:
    (OUT / f).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / f, OUT / f)
for d in DIRS:
    shutil.copytree(ROOT / d, OUT / d, ignore=shutil.ignore_patterns("__pycache__", "_*"))

# Fresh database + matching key, created by the submitted code itself
env = dict(os.environ, MEDIVAULT_DATA_DIR=str(OUT), PYTHONDONTWRITEBYTECODE="1")
subprocess.run([sys.executable, "-c",
                "import database as db, audit\n"
                "if db.init_db(): audit.log_action(None, 'system', audit.SYSTEM_INIT, 'Database created and seeded')\n"
                "print('patients:', len(db.get_patients()), '| chain valid:', audit.verify_chain()[0])"],
               cwd=OUT, env=env, check=True)

archive = shutil.make_archive(str(OUT_PARENT / "MediVault_Assignment4"), "zip", OUT_PARENT, OUT.name)
size = Path(archive).stat().st_size / 1e6
print(f"submission folder: {OUT}")
print(f"zip: {archive} ({size:.1f} MB)")
for w in warnings:
    print("WARNING:", w)
