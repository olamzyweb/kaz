"""Browser controller for Chrome/Chromium."""
from __future__ import annotations
import subprocess
import shutil
import urllib.parse
from app.core.config import get_config

class BrowserController:
    def __init__(self):
        cfg = get_config()
        self.default_browser = cfg.get("browser.default", "google-chrome")
        self.fallback = cfg.get("browser.fallback", "firefox")

    def _bin(self) -> str | None:
        for b in [self.default_browser, self.fallback, "google-chrome", "chromium", "brave-browser", "firefox"]:
            if shutil.which(b):
                return b
        return shutil.which(self.default_browser)

    async def open(self, url: str | None = None) -> tuple[bool, str]:
        bin_ = self._bin()
        if not bin_:
            return False, f"No browser found (tried {self.default_browser})."
        try:
            cmd = [bin_]
            if url:
                cmd.append(url)
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            return True, f"Opened {url or 'browser'} via {bin_}."
        except Exception as e:
            return False, str(e)

    async def new_tab(self, url: str | None = None) -> tuple[bool, str]:
        return await self.open(url)

    async def navigate(self, url: str) -> tuple[bool, str]:
        return await self.open(url)

    async def search(self, query: str, engine: str = "google") -> tuple[bool, str]:
        engines = {
            "google": f"https://www.google.com/search?q={urllib.parse.quote(query)}",
            "youtube": f"https://www.youtube.com/results?search_query={urllib.parse.quote(query)}",
            "ddg": f"https://duckduckgo.com/?q={urllib.parse.quote(query)}",
        }
        url = engines.get(engine, engines["google"])
        return await self.open(url)

    async def get_current_url(self) -> str:
        try:
            from playwright.async_api import async_playwright
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                page = await browser.new_page()
                url = page.url
                await browser.close()
                return url
        except Exception as e:
            return f"http://localhost (Playwright introspection: {e})"

    async def get_page_title(self) -> str:
        try:
            from playwright.async_api import async_playwright
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                page = await browser.new_page()
                title = await page.title()
                await browser.close()
                return title or "Active Page"
        except Exception as e:
            return f"Active Desktop Page (Playwright introspection: {e})"
