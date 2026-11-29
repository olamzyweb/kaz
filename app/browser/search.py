"""Web search with no API key: Brave results page first (accurate), Bing as backup, Wikipedia for facts.

DuckDuckGo blocks scripted requests, and Bing returns off-topic results for question-style queries,
so Brave is the primary source.
"""
from __future__ import annotations
import base64
import re
from typing import List
from urllib.parse import parse_qs, quote, urlparse

import httpx

UA = "Mozilla/5.0 (X11; Linux x86_64; rv:130.0) Gecko/20100101 Firefox/130.0"

def _decode_bing_url(href: str) -> str:
    """Bing wraps result links in /ck/a?...&u=a1<base64url>. Return the real URL."""
    try:
        u = parse_qs(urlparse(href).query).get("u", [""])[0]
        if u.startswith("a1"):
            raw = u[2:]
            return base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)).decode()
    except Exception:
        pass
    return href

HEADERS = {"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,*/*;q=0.8", "Accept-Language": "en-US,en;q=0.5"}

class WebSearchProvider:
    async def search(self, query: str, num: int = 5) -> List[dict]:
        """Returns [{title, url, snippet}], possibly empty. Never fabricates a placeholder result."""
        for source in (self._brave, self._bing):
            try:
                res = await source(query, num)
                if res:
                    return res
            except Exception:
                continue
        return []

    async def _brave(self, query: str, num: int) -> List[dict]:
        from bs4 import BeautifulSoup
        async with httpx.AsyncClient(timeout=10, follow_redirects=True, headers=HEADERS) as client:
            r = await client.get("https://search.brave.com/search", params={"q": query})
        if r.status_code != 200:
            return []
        soup = BeautifulSoup(r.text, "lxml")
        out = []
        for d in soup.select("div.snippet[data-type='web']"):
            a = d.select_one("a[href^=http]")
            t = d.select_one(".title, .snippet-title") or a
            p = d.select_one(".snippet-description, .content")
            if not a or not t:
                continue
            out.append({"title": t.get_text(" ", strip=True), "url": a["href"],
                        "snippet": re.sub(r"\s+", " ", p.get_text(" ", strip=True)) if p else ""})
            if len(out) >= num:
                break
        return out

    async def _bing(self, query: str, num: int) -> List[dict]:
        from bs4 import BeautifulSoup
        async with httpx.AsyncClient(timeout=10, follow_redirects=True) as client:
            r = await client.get("https://www.bing.com/search", params={"q": query, "setlang": "en"}, headers=HEADERS)
        if r.status_code != 200:
            return []
        soup = BeautifulSoup(r.text, "lxml")
        out = []
        for li in soup.select("li.b_algo")[: num * 2]:
            a = li.select_one("h2 a")
            if not a:
                continue
            p = li.select_one(".b_caption p") or li.select_one("p")
            out.append({"title": a.get_text(" ", strip=True), "url": _decode_bing_url(a.get("href", "")),
                        "snippet": re.sub(r"\s+", " ", p.get_text(" ", strip=True)) if p else ""})
            if len(out) >= num:
                break
        return out

    async def wikipedia_summary(self, query: str) -> str:
        """One short factual paragraph from Wikipedia for the best-matching article, or ''."""
        try:
            async with httpx.AsyncClient(timeout=8, follow_redirects=True, headers={"User-Agent": "KAZ-AI/0.2"}) as client:
                s = await client.get("https://en.wikipedia.org/w/api.php", params={
                    "action": "query", "list": "search", "srsearch": query, "format": "json", "srlimit": 1})
                hits = s.json().get("query", {}).get("search", [])
                if not hits:
                    return ""
                title = hits[0]["title"]
                r = await client.get(f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote(title.replace(' ', '_'))}")
                return (r.json().get("extract") or "")[:700]
        except Exception:
            return ""

    async def open_and_extract(self, url: str, limit: int = 3000) -> str:
        """Readable text from a page (scripts/nav stripped)."""
        from bs4 import BeautifulSoup
        try:
            async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
                r = await client.get(url, headers={"User-Agent": UA})
                r.raise_for_status()
            soup = BeautifulSoup(r.text, "lxml")
            for t in soup(["script", "style", "nav", "footer", "header", "aside", "form", "noscript"]):
                t.decompose()
            return re.sub(r"\s+", " ", soup.get_text(" ", strip=True))[:limit]
        except Exception as e:
            return f"[fetch error: {e}]"
