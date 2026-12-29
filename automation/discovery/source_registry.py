"""Carnet de sources : une source découvre, elle ne publie jamais (04 §3)."""
from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urlparse


@dataclass
class Source:
    id: int | None = None
    kind: str = "DIRECTORY"  # LABEL | ASSOCIATION | DIRECTORY | OPEN_DATA | ALERT
    name: str = ""
    url: str = ""
    country_code: str | None = None
    language: str | None = None
    feed_url: str | None = None
    sitemap_url: str | None = None
    label_id: int | None = None
    enabled: bool = True

    @property
    def domain(self) -> str:
        return (urlparse(self.url).hostname or "").lower()


# Sources de départ (annuaires/labels publics bien connus, à valider humainement).
STARTER_SOURCES: list[Source] = [
    Source(kind="DIRECTORY", name="OpenStreetMap — fermes (ODbL)", url="https://www.openstreetmap.org",
           language=None),
    Source(kind="ASSOCIATION", name="Réseau des éleveurs-prairies (exemple à valider)",
           url="https://example.invalid/sources/prairies", country_code="FR", language="fr"),
]


class SourceRegistry:
    def __init__(self, sources: list[Source] | None = None):
        self.sources = list(sources) if sources is not None else list(STARTER_SOURCES)

    @classmethod
    def from_db(cls, db) -> "SourceRegistry":
        rows = db.fetchall(
            "select id, kind, name, url, country_code, language, feed_url, sitemap_url, "
            "label_id, enabled from public.sources where enabled order by id"
        )
        return cls([Source(**{k: r.get(k) for k in
                    ("id", "kind", "name", "url", "country_code", "language",
                     "feed_url", "sitemap_url", "label_id", "enabled")}) for r in rows])

    def enabled_sources(self, country_code: str | None = None,
                        language: str | None = None) -> list[Source]:
        out = []
        for s in self.sources:
            if not s.enabled:
                continue
            if country_code and s.country_code not in (None, country_code):
                continue
            if language and s.language not in (None, language):
                continue
            out.append(s)
        return out

    def by_domain(self, domain: str) -> Source | None:
        domain = domain.lower()
        for s in self.sources:
            if s.domain == domain:
                return s
        return None

    def urls_to_read(self, country_code: str | None = None,
                     language: str | None = None) -> list[str]:
        urls = []
        for s in self.enabled_sources(country_code, language):
            for u in (s.url, s.feed_url, s.sitemap_url):
                if u and u not in urls:
                    urls.append(u)
        return urls
