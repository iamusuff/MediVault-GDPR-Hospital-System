"""
tools/capture_screenshots.py - Play a realistic scenario in a real browser and
capture the screenshots used in the report and README.

Uses a throwaway data folder (MEDIVAULT_DATA_DIR), so the real database is never touched.
Requires the dev-only tool Playwright:  pip install playwright && playwright install chromium

    python tools/capture_screenshots.py [output_dir]
"""

import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "report" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)
PORT = 8631
URL = f"http://localhost:{PORT}"
STREAMLIT = ROOT / ".venv" / ("Scripts/streamlit.exe" if os.name == "nt" else "bin/streamlit")


def start_server():
    env = dict(os.environ, MEDIVAULT_DATA_DIR=tempfile.mkdtemp(prefix="medivault_shots_"))
    proc = subprocess.Popen([str(STREAMLIT), "run", "app.py", "--server.headless", "true", "--server.port", str(PORT)],
                            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(80):
        try:
            urllib.request.urlopen(URL + "/_stcore/health", timeout=1)
            return proc
        except Exception:
            time.sleep(0.5)
    proc.terminate()
    raise RuntimeError("server did not start")


class Session:
    def __init__(self, browser, scheme="light"):
        self.ctx = browser.new_context(viewport={"width": 1440, "height": 900}, color_scheme=scheme,
                                       device_scale_factor=1.5)
        self.page = self.ctx.new_page()

    def wait(self, ms=1800):
        self.page.wait_for_timeout(ms)

    def shot(self, name, full=False):
        self.wait(900)
        self.page.screenshot(path=OUT / f"{name}.png", full_page=full)
        print("captured", name)

    def login(self, user, pw, shot_login=None, shot_consent=None):
        p = self.page
        p.goto(URL)
        p.wait_for_selector("text=Sign in", timeout=30000)
        self.wait(1200)
        if shot_login:
            self.shot(shot_login)
        p.get_by_label("Username").fill(user)
        p.get_by_label("Password", exact=True).fill(pw)
        p.get_by_role("button", name="Sign in").click()
        p.locator('button:has-text("I accept"), [data-testid="stSidebar"]').first.wait_for(timeout=30000)
        self.wait(1200)
        if p.get_by_role("button", name="I accept").count():
            if shot_consent:
                self.shot(shot_consent)
            p.get_by_role("button", name="I accept").click()
        self.wait(2500)

    def nav(self, name):
        self.page.locator('[data-testid="stSidebar"] label').filter(has_text=name).first.click()
        self.wait(2500)

    def close(self):
        self.ctx.close()


def main():
    server = start_server()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()

            # 1. Receptionist registers a patient
            s = Session(browser)
            s.login("Ahmed_recep", "rec123", shot_login="01_login", shot_consent="02_consent")
            p = s.page
            p.get_by_label("Full name").fill("Imran Sheikh")
            p.get_by_label("Contact number").fill("0302-7654321")
            p.get_by_label("Diagnosis").fill("Bronchitis")
            p.get_by_text("The patient has given informed consent").click()
            s.shot("03_receptionist_register_filled")
            p.get_by_role("button", name="Save patient").click()
            s.wait(2500)
            s.shot("04_receptionist_saved")
            s.nav("Registered records")
            s.shot("05_receptionist_records")
            s.close()

            # 2. Doctor before anonymization
            s = Session(browser)
            s.login("Dr. Ali", "doc123")
            s.shot("06_doctor_before_anonymization")
            s.close()

            # 3. Admin: overview, anonymization before/after, raw with purpose, decrypt, audit log
            s = Session(browser)
            s.login("Umer_admin", "admin123")
            s.shot("07_admin_overview")
            s.nav("Patient records")
            s.shot("08_anonymization_before")
            s.page.get_by_role("button", name="Anonymize Data").click()
            s.wait(2500)
            s.shot("09_anonymization_after")
            s.page.get_by_text("Raw (decrypted)").click()
            s.wait(1500)
            s.page.locator('[class*="st-key-raw_purpose"]').get_by_role("combobox").click()
            s.page.get_by_role("option", name="Ongoing patient treatment").click()
            s.wait(2000)
            s.shot("10_raw_with_purpose")
            s.page.get_by_text("Anonymized", exact=True).click()
            s.wait(2000)
            s.page.locator('[class*="st-key-card_decrypt"]').scroll_into_view_if_needed()
            s.page.locator('[class*="st-key-decrypt_purpose"]').get_by_role("combobox").click()
            s.page.get_by_role("option", name="Internal audit / incident investigation").click()
            s.wait(1200)
            s.page.get_by_role("button", name="Decrypt").click()
            s.wait(2000)
            s.page.locator('[class*="st-key-card_decrypt"]').screenshot(path=OUT / "11_decrypt_single_record.png")
            print("captured 11_decrypt_single_record")
            s.nav("Integrity Audit Log")
            s.page.get_by_role("button", name="Verify now").click()
            s.wait(2000)
            s.shot("12_integrity_audit_log", full=True)
            s.nav("Analytics")
            s.wait(1500)
            s.shot("13_analytics", full=True)
            s.nav("GDPR & retention")
            s.shot("14_gdpr_retention", full=True)
            s.nav("Backup & export")
            s.page.get_by_role("button", name="Create backup").click()
            s.wait(2000)
            s.shot("15_backup_export")
            s.nav("Manage records")
            s.shot("16_manage_records", full=True)
            s.nav("Overview")
            s.shot("17_admin_overview_after")
            s.close()

            # 4. Doctor after anonymization
            s = Session(browser)
            s.login("Dr. Ali", "doc123")
            s.shot("18_doctor_after_anonymization")
            s.close()

            # 5. Dark mode
            s = Session(browser, "dark")
            s.login("Umer_admin", "admin123")
            s.shot("19_dark_overview")
            s.nav("Analytics")
            s.shot("20_dark_analytics")
            s.close()
            browser.close()
    finally:
        server.terminate()
    print("saved to", OUT)


if __name__ == "__main__":
    main()
