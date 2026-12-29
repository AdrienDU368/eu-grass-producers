"""Lecture Firecrawl en dernier recours : 25 pages/jour au plus (quota)."""
from __future__ import annotations

from typing import Callable

from .light_reader import PageText, content_hash_of, default_resolver, is_public_url


class FirecrawlReader:
    def __init__(self, api_key: str | None, quota_reserve: Callable[[str, str, int], bool],
                 *, transport=None, timeout: float = 20.0, resolver=default_resolver):
        self.api_key = api_key
        self._reserve = quota_reserve
        self.transport = transport
        self.timeout = timeout
        self.resolver = resolver

    def read(self, url: str) -> PageText:
        if not self.api_key:
            raise RuntimeError("FIRECRAWL_API_KEY manquant")
        if not is_public_url(url, self.resolver):
            raise RuntimeError("URL non publique refusée")
        # Quota compté AVANT l'appel (R12), plafond journalier 25 géré par consume_quota.
        if not self._reserve("FIRECRAWL", "PAGES", 1):
            raise RuntimeError("PAUSED_QUOTA FIRECRAWL/PAGES")
        import httpx

        with httpx.Client(timeout=self.timeout, transport=self.transport) as client:
            resp = client.post(
                "https://api.firecrawl.dev/v1/scrape",
                headers={"Authorization": f"Bearer {self.api_key}",
                         "Content-Type": "application/json"},
                json={"url": url, "formats": ["markdown"]},
            )
            resp.raise_for_status()
            payload = resp.json()
        text = ((payload.get("data") or {}).get("markdown") or payload.get("markdown") or "")
        return PageText(url=url, final_url=url, title="", text=text,
                        content_hash=content_hash_of(text), size_bytes=len(text.encode()))
