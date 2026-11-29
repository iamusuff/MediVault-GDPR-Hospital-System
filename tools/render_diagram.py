"""Render report/diagram.svg to report/diagram_cia_layers.png (dev tool, needs Playwright)."""
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
svg = (ROOT / "report" / "diagram.svg").read_text(encoding="utf-8")
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1000, "height": 640}, device_scale_factor=2)
    page.set_content(f'<html><body style="margin:0">{svg}</body></html>')
    page.locator("svg").first.screenshot(path=str(ROOT / "report" / "diagram_cia_layers.png"))
    browser.close()
print("rendered report/diagram_cia_layers.png")
