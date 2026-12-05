from __future__ import annotations

import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = os.environ.get("ARCHIVELAB_URL", "http://127.0.0.1:8765/")
BROWSER = os.environ.get("CHROMIUM_PATH") or next((p for p in [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
] if Path(p).is_file()), None)
if not BROWSER:
    raise SystemExit("Set CHROMIUM_PATH or install Chrome/Edge to capture the running application.")

screens = [
    ("01-home.png", "#home", 1600, 1000),
    ("02-library.png", "#library", 1600, 1000),
    ("03-category-software.png", "#category/Software", 1600, 1000),
    ("04-search.png", "#search?q=SQLite%20database&category=Software&exact=1", 1600, 1000),
    ("05-reader.png", "#read/PLACEHOLDER?page=1", 1600, 1000),
    ("06-about.png", "#about", 1600, 1000),
    ("07-home-mobile.png", "#home", 390, 844),
    ("08-search-mobile.png", "#search?q=rotor", 390, 844),
]
external, errors, captures = [], [], []
(ROOT / "captures").mkdir(exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=BROWSER, headless=True,
                                args=["--disable-background-networking", "--disable-component-update", "--no-first-run"])
    context = browser.new_context()
    page = context.new_page()
    page.route("**/*", lambda route: route.continue_() if
               (not route.request.url.startswith(("http://", "https://")) or route.request.url.startswith("http://127.0.0.1:"))
               else route.abort())
    page.on("request", lambda req: external.append(req.url) if
            req.url.startswith(("http://", "https://")) and not req.url.startswith("http://127.0.0.1:") else None)
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(BASE + "#home", wait_until="networkidle", timeout=30000)
    page.wait_for_function("window.location.hash === '#home' && document.querySelectorAll('.document-row').length > 0", timeout=15000)
    api = page.request
    bootstrap = api.get(BASE.rstrip("/") + "/api/bootstrap").json()
    first_id = bootstrap["documents"][0]["document_id"]
    for name, route, width, height in screens:
        route = route.replace("PLACEHOLDER", first_id)
        page.set_viewport_size({"width": width, "height": height})
        page.goto(BASE + route, wait_until="networkidle", timeout=30000)
        page.wait_for_selector("#view h1", timeout=15000)
        if route.startswith("#search?"):
            page.wait_for_function("document.querySelector('#search-results')?.textContent.includes('result')", timeout=15000)
        page.wait_for_timeout(1200)
        path = ROOT / "captures" / name
        page.screenshot(path=str(path), full_page=False)
        captures.append({"file": name, "viewport": [width, height], "route": route})
    browser.close()
audit = {"captures": captures, "page_errors": errors, "external_http_requests": external}
(ROOT / "captures" / "capture-audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"capture_count": len(captures), "page_errors": errors, "external_http_requests": external}, indent=2))

