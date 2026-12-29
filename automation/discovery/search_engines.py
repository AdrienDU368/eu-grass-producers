"""Moteurs de recherche gratuits : Bright Data > Exa > Tavily (04 §5.1).

Quota compté AVANT chaque appel ; 429 ou plafond -> moteur suivant gratuit,
jamais de bascule payante (R11). L'extrait d'un moteur sert à choisir les pages
à ouvrir, jamais comme preuve.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from automation.core.quota_manager import QuotaManager


@dataclass
class SearchHit:
    url: str
    title: str = ""
    snippet: str = ""
    engine: str = ""


class SearchEngine:
    name = ""
    service = ""
    metric = "CREDITS"
    per_run_cap = 0

    def __init__(self, api_key: str | None, quota: QuotaManager, *, transport=None):
        self.api_key = api_key
        self.quota = quota
        self.transport = transport

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def _post(self, url: str, headers: dict, payload: dict) -> dict:
        import httpx

        with httpx.Client(timeout=30, transport=self.transport) as client:
            resp = client.post(url, headers=headers, json=payload)
            if resp.status_code == 429:
                self.quota.record_rate_limit(self.service)
                raise RuntimeError(f"429 {self.name}")
            resp.raise_for_status()
            return resp.json()

    def search(self, query: str, country: str | None = None) -> list[SearchHit]:
        raise NotImplementedError


class BrightDataEngine(SearchEngine):
    name, service, metric, per_run_cap = "BRIGHT_DATA", "BRIGHT_DATA", "CREDITS", 32

    def search(self, query: str, country: str | None = None) -> list[SearchHit]:
        if not self.quota.reserve(self.service, self.metric, 1):
            raise RuntimeError("PAUSED_QUOTA BRIGHT_DATA")
        payload = self._post(
            "https://api.brightdata.com/request",
            {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            {"zone": "serp", "url": f"https://www.google.com/search?q="
             f"{query}&gl={(country or 'eu').lower()}", "format": "json"},
        )
        hits = []
        for item in payload.get("organic") or payload.get("results") or []:
            if isinstance(item, dict) and item.get("link"):
                hits.append(SearchHit(item["link"], item.get("title", ""),
                                      item.get("description", ""), self.name))
        return hits


class ExaEngine(SearchEngine):
    name, service, metric, per_run_cap = "EXA", "EXA", "SEARCHES", 9

    def search(self, query: str, country: str | None = None) -> list[SearchHit]:
        if not self.quota.reserve(self.service, self.metric, 1):
            raise RuntimeError("PAUSED_QUOTA EXA")
        payload = self._post(
            "https://api.exa.ai/search",
            {"x-api-key": self.api_key or "", "Content-Type": "application/json"},
            {"query": query, "numResults": 10, "type": "auto",
             "contents": {"text": {"maxCharacters": 500}}},
        )
        return [SearchHit(r["url"], r.get("title", ""), (r.get("text") or "")[:500], self.name)
                for r in payload.get("results", []) if r.get("url")]


class TavilyEngine(SearchEngine):
    name, service, metric, per_run_cap = "TAVILY", "TAVILY", "CREDITS", 6

    def search(self, query: str, country: str | None = None) -> list[SearchHit]:
        if not self.quota.reserve(self.service, self.metric, 1):
            raise RuntimeError("PAUSED_QUOTA TAVILY")
        payload = self._post(
            "https://api.tavily.com/search",
            {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            {"query": query, "max_results": 6, "search_depth": "basic"},
        )
        return [SearchHit(r["url"], r.get("title", ""), r.get("content", ""), self.name)
                for r in payload.get("results", []) if r.get("url")]


class SearchRouter:
    """Ordre Bright Data > Exa > Tavily ; bascule gratuite sur 429/quota."""

    def __init__(self, engines: list[SearchEngine]):
        self.engines = engines

    def search(self, query: str, country: str | None = None) -> list[SearchHit]:
        last_error: Exception | None = None
        for engine in self.engines:
            if not engine.available:
                continue
            try:
                return engine.search(query, country)
            except Exception as exc:
                last_error = exc
                continue
        if last_error is not None:
            raise last_error
        raise RuntimeError("aucun moteur de recherche configuré")
