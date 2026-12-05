from __future__ import annotations

import json
import os
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CHROME = os.environ.get("CHROMIUM_PATH") or r"C:\Program Files\Google\Chrome\Application\chrome.exe"
APP = os.environ.get("ARCHIVELAB_URL", "http://127.0.0.1:8766/")


class StaticHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT / "docs"), **kwargs)

    def log_message(self, _format, *_args):
        pass


def main():
    if not Path(CHROME).is_file():
        raise SystemExit("Set CHROMIUM_PATH to a local Chromium/Chrome executable.")
    static_server = ThreadingHTTPServer(("127.0.0.1", 0), StaticHandler)
    threading.Thread(target=static_server.serve_forever, daemon=True).start()
    static_url = f"http://127.0.0.1:{static_server.server_port}/"
    errors, external, checks = [], [], []
    captures = []
    (ROOT / "captures").mkdir(exist_ok=True)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=CHROME, headless=True,
                                        args=["--disable-background-networking", "--disable-component-update", "--no-first-run"])
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.route("**/*", lambda route: route.continue_() if
                       not route.request.url.startswith(("http://", "https://")) or
                       route.request.url.startswith("http://127.0.0.1:") else route.abort())
            page.on("request", lambda req: external.append(req.url) if
                    req.url.startswith(("http://", "https://")) and not req.url.startswith("http://127.0.0.1:") else None)
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.goto(APP + "#home", wait_until="networkidle")
            page.locator(".document-row").nth(4).wait_for()
            bootstrap = page.request.get(APP.rstrip("/") + "/api/bootstrap").json()
            first_id = bootstrap["documents"][0]["document_id"]
            routes = ["#home", "#library", "#category/Software", "#search?q=rotor", f"#read/{first_id}?page=1", "#about"]
            for width, height in [(1920, 1080), (1600, 900), (1366, 768), (1024, 768), (390, 844)]:
                page.set_viewport_size({"width": width, "height": height})
                for route in routes:
                    page.goto(APP + route, wait_until="domcontentloaded")
                    page.wait_for_selector("#view h1")
                    if route.startswith("#read/"):
                        page.wait_for_selector("iframe[src*='/api/media?']")
                    metrics = page.evaluate("() => ({scrollWidth:document.documentElement.scrollWidth,innerWidth:window.innerWidth,title:document.querySelector('#view h1')?.textContent})")
                    checks.append({"viewport": [width, height], "route": route, **metrics,
                                   "horizontal_overflow": metrics["scrollWidth"] > metrics["innerWidth"]})
            for filename, url, viewport in [
                ("09-static-preview.png", static_url, {"width": 1440, "height": 900}),
                ("10-static-search.png", static_url, {"width": 390, "height": 844}),
            ]:
                page.set_viewport_size(viewport)
                page.goto(url, wait_until="networkidle")
                page.wait_for_selector("#doc-count")
                if page.locator("#doc-count").inner_text() != "5":
                    raise AssertionError("Static preview did not load the five-document demo index.")
                page.get_by_text("Static demonstration — the full application requires a local Python environment.", exact=True).wait_for()
                if "search" in filename:
                    page.locator("#query").fill("rotor")
                    page.locator("#search-button").click()
                    page.locator("#results").get_by_text("Rotor Balance Field Guide", exact=False).wait_for()
                page.screenshot(path=str(ROOT / "captures" / filename), full_page=True)
                captures.append({"file": filename, "viewport": [viewport["width"], viewport["height"]],
                                 "route": "static preview" if "search" not in filename else "static preview search: rotor"})
            browser.close()
    finally:
        static_server.shutdown()
        static_server.server_close()
    audit = {"app_route_checks": checks, "captures": captures, "page_errors": errors,
             "external_http_requests": external}
    (ROOT / "captures" / "browser-validation.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"route_checks": len(checks), "mobile_overflow": sum(x["horizontal_overflow"] for x in checks if x["viewport"][0] == 390),
                      "page_errors": errors, "external_http_requests": external, "captures": captures}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
