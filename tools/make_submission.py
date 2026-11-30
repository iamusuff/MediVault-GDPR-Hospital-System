"""
tools/make_submission.py - Assemble the assignment submission.

    python tools/make_submission.py

Creates  submission/MediVault_Assignment4/  and  submission/MediVault_Assignment4.zip  with:
  source code (.py) + views/ + tests/ + .streamlit/, a FRESH hospital.db with its matching
  secret.key (generated inside the submission folder; your working database is not touched),
  Assignment4.ipynb, the report PDF and supporting docs.
Export the Word report to a PDF inside report/ first (Word: Save As PDF). Exactly one PDF must be
there; it is copied under its own file name (e.g. your RollNo_..._Report.pdf).
"""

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
         "report/IMPLEMENTATION_NOTES.md", "report/COMPLIANCE_CHECKLIST.md",
         "report/diagram_cia_layers.png"]
DIRS = ["views", "tests", "report/screenshots"]

warnings = []
pdfs = sorted((ROOT / "report").glob("*.pdf"))
if len(pdfs) != 1:
    sys.exit(f"Expected exactly one report PDF in report/, found {len(pdfs)}: {[x.name for x in pdfs]}. "
             "Export the Word report with File > Save As > PDF into the report folder.")
FILES.append("report/" + pdfs[0].name)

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
