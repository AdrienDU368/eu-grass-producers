"""Alertes (ex. Google Alerts) relevées dans la boîte : liens de découverte."""
from __future__ import annotations

import re
from urllib.parse import unquote, urlparse

URL_RE = re.compile(r"https?://[^\s\"'<>\]]+")


def extract_urls(text: str) -> list[str]:
    """Extrait les URLs http(s), décode les redirections d'alerte connues, dédoublonne."""
    out, seen = [], set()
    for raw in URL_RE.findall(text or ""):
        url = raw.rstrip(").,;")
        # Google Alerts enveloppe les liens : .../url?q=<vraie-url>&...
        m = re.search(r"[?&]q=(https?%3A%2F%2F[^&]+)", url)
        if m:
            url = unquote(m.group(1))
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            continue
        if parsed.hostname.endswith("google.com") and "/url" in parsed.path and "q=" not in url:
            continue
        if url not in seen:
            seen.add(url)
            out.append(url)
    return out
