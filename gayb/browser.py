from __future__ import annotations

import importlib.util
from pathlib import Path
from urllib.parse import quote, urlparse


class BrowserError(RuntimeError):
    pass


class BrowserUnavailableError(BrowserError):
    pass


class BrowserController:
    def __init__(self, headless: bool = False):
        self.headless = bool(headless)
        self._last_url = ""

    @property
    def available(self) -> bool:
        return importlib.util.find_spec("playwright") is not None

    @staticmethod
    def validate_url(url: str) -> str:
        if not isinstance(url, str) or not url.strip():
            raise ValueError("L’URL est vide.")
        parsed = urlparse(url.strip())
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("Seules les URL HTTP et HTTPS sont autorisées.")
        return url.strip()

    def _run(self, callback):
        if not self.available:
            raise BrowserUnavailableError(
                "Playwright est absent : installe requirements-desktop.txt puis "
                "'playwright install chromium'."
            )
        from playwright.sync_api import sync_playwright

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=self.headless)
            try:
                page = browser.new_page()
                return callback(page)
            finally:
                browser.close()

    def goto(self, url: str) -> dict[str, str]:
        valid_url = self.validate_url(url)

        def action(page):
            page.goto(valid_url, wait_until="domcontentloaded", timeout=30000)
            return {"url": page.url, "title": page.title()}

        result = self._run(action)
        self._last_url = result["url"]
        return result

    def search(self, query: str) -> dict[str, str]:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("La recherche est vide.")
        url = f"https://duckduckgo.com/?q={quote(query.strip())}"
        return self.goto(url)

    def screenshot(self, output: str | Path, url: str | None = None) -> dict[str, str]:
        target_url = self.validate_url(url or self._last_url)
        destination = Path(output).expanduser()
        if destination.suffix.lower() != ".png":
            raise ValueError("La capture doit être un fichier .png.")
        destination.parent.mkdir(parents=True, exist_ok=True)

        def action(page):
            page.goto(target_url, wait_until="domcontentloaded", timeout=30000)
            page.screenshot(path=str(destination), full_page=True)
            return {"url": page.url, "path": str(destination)}

        return self._run(action)
