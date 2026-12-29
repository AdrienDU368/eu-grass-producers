"""Respect strict de robots.txt, User-Agent identifiable (04 §6.2)."""
from __future__ import annotations

from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

USER_AGENT = "EUGrassProducersBot"


def parse_robots(text: str, base_url: str) -> RobotFileParser:
    parser = RobotFileParser(url=base_url.rstrip("/") + "/robots.txt")
    parser.parse(text.splitlines())
    return parser


def is_allowed(url: str, robots_text: str | None, user_agent: str = USER_AGENT) -> bool:
    """Sans robots.txt lisible (404), le spec n'autorise pas le contournement :
    on suit la règle usuelle (absence = autorisé), mais tout refus est respecté."""
    if robots_text is None:
        return True
    parsed = urlparse(url)
    base = f"{parsed.scheme}://{parsed.netloc}"
    parser = parse_robots(robots_text, base)
    return bool(parser.can_fetch(user_agent, url))


def robots_url_for(url: str) -> str:
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}/robots.txt"


class RobotsCache:
    """Petit cache mémoire domaine -> texte robots.txt (None = échec de lecture)."""

    def __init__(self, fetcher=None):
        self._cache: dict[str, str | None] = {}
        self._fetcher = fetcher  # callable(url)->str|None, injectable en test

    def _fetch(self, url: str) -> str | None:
        if self._fetcher is not None:
            return self._fetcher(url)
        import httpx

        with httpx.Client(timeout=20, headers={"User-Agent": USER_AGENT}) as client:
            resp = client.get(url)
            return resp.text if resp.status_code == 200 else None

    def allowed(self, url: str, user_agent: str = USER_AGENT) -> bool:
        parsed = urlparse(url)
        key = f"{parsed.scheme}://{parsed.netloc}"
        if key not in self._cache:
            try:
                self._cache[key] = self._fetch(robots_url_for(url))
            except Exception:
                self._cache[key] = None
        return is_allowed(url, self._cache[key], user_agent)
