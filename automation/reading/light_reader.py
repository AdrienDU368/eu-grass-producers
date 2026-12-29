"""Lecture légère httpx + selectolax (04 §6.2).

Garde-fous : robots.txt, IP privées refusées y compris après redirection,
5 Mo max, timeout 20 s, 5 s entre pages d'un même site, 5 pages max par ferme.
Aucun contournement de captcha/connexion.
"""
from __future__ import annotations

import hashlib
import ipaddress
import socket
import time
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse

from .robots_txt import USER_AGENT, RobotsCache

MAX_BYTES = 5 * 1024 * 1024
TIMEOUT_SECONDS = 20.0
DELAY_BETWEEN_PAGES = 5.0
MAX_PAGES_PER_FARM = 5


class PrivateAddressBlocked(Exception):
    pass


class PageTooLarge(Exception):
    pass


class RobotsDisallowed(Exception):
    pass


def _ip_is_blocked(ip: str) -> bool:
    addr = ipaddress.ip_address(ip)
    return bool(addr.is_private or addr.is_loopback or addr.is_link_local
                or addr.is_reserved or addr.is_multicast or addr.is_unspecified)


def default_resolver(host: str) -> list[str]:
    return [info[4][0] for info in socket.getaddrinfo(host, None)]


def assert_public_host(host: str, resolver=default_resolver) -> None:
    """Refuse toute adresse privée/interne résolue pour ce nom d'hôte."""
    if not host:
        raise PrivateAddressBlocked("hôte vide")
    try:
        ips = resolver(host)
    except Exception as exc:
        raise PrivateAddressBlocked(f"résolution impossible: {host}") from exc
    if not ips:
        raise PrivateAddressBlocked(f"aucune adresse: {host}")
    for ip in ips:
        if _ip_is_blocked(ip):
            raise PrivateAddressBlocked(f"adresse non publique pour {host}")


def is_public_url(url: str, resolver=default_resolver) -> bool:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return False
    try:
        assert_public_host(parsed.hostname, resolver)
        return True
    except PrivateAddressBlocked:
        return False


@dataclass
class PageText:
    url: str
    final_url: str
    title: str
    text: str
    content_hash: str
    size_bytes: int
    links: list[str] = field(default_factory=list)


def content_hash_of(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def extract_links(html: str, base_url: str, *, limit: int = 80) -> list[str]:
    """Liens internes du même domaine, sans ancre ni javascript (pour les 5 pages max)."""
    try:
        from selectolax.lexbor import LexborHTMLParser as HTMLParser
    except Exception:  # selectolax < 1.0
        from selectolax.parser import HTMLParser

    base_host = (urlparse(base_url).hostname or "").lower()
    tree = HTMLParser(html)
    out: list[str] = []
    seen: set[str] = set()
    for node in tree.css("a[href]"):
        href = (node.attributes.get("href") or "").strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        absolute = urljoin(base_url, href)
        parsed = urlparse(absolute)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            continue
        if parsed.hostname.lower() != base_host:
            continue
        clean = parsed._replace(fragment="").geturl()
        if clean not in seen:
            seen.add(clean)
            out.append(clean)
        if len(out) >= limit:
            break
    return out


def extract_text(html: str) -> tuple[str, str]:
    """Titre + texte nettoyé via selectolax (sans script/style/navigation)."""
    try:
        from selectolax.lexbor import LexborHTMLParser as HTMLParser
    except Exception:  # selectolax < 1.0
        from selectolax.parser import HTMLParser

    tree = HTMLParser(html)
    title = ""
    node = tree.css_first("title")
    if node is not None:
        title = node.text(strip=True)
    for selector in ("script", "style", "noscript", "nav", "header", "footer", "form"):
        for el in tree.css(selector):
            el.decompose()
    body = tree.body
    raw = body.text(separator="\n") if body is not None else tree.text(separator="\n")
    lines = [" ".join(line.split()) for line in raw.splitlines()]
    text = "\n".join(line for line in lines if line)
    return title, text


class LightReader:
    def __init__(
        self,
        *,
        user_agent: str = USER_AGENT,
        timeout: float = TIMEOUT_SECONDS,
        max_bytes: int = MAX_BYTES,
        delay_between_pages: float = DELAY_BETWEEN_PAGES,
        max_pages: int = MAX_PAGES_PER_FARM,
        resolver=default_resolver,
        transport=None,
        sleep_fn=time.sleep,
        robots_cache: RobotsCache | None = None,
        clock=time.monotonic,
    ):
        self.user_agent = user_agent
        self.timeout = timeout
        self.max_bytes = max_bytes
        self.delay_between_pages = delay_between_pages
        self.max_pages = max_pages
        self.resolver = resolver
        self.transport = transport
        self._sleep = sleep_fn
        self._clock = clock
        self.robots = robots_cache or RobotsCache()
        self._last_fetch: dict[str, float] = {}
        self._pages_read = 0

    def reset_farm(self) -> None:
        self._pages_read = 0

    def _wait_between_pages(self, host: str) -> None:
        last = self._last_fetch.get(host)
        if last is not None:
            wait = self.delay_between_pages - (self._clock() - last)
            if wait > 0:
                self._sleep(wait)
        self._last_fetch[host] = self._clock()

    def read(self, url: str) -> PageText:
        """Lit une page en vérifiant chaque redirection (IP privées incluses)."""
        import httpx

        if self._pages_read >= self.max_pages:
            raise RuntimeError("MAX_PAGES_PER_FARM atteint (5 pages par ferme)")
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise PrivateAddressBlocked("URL invalide")
        if not self.robots.allowed(url, self.user_agent):
            raise RobotsDisallowed(url)
        self._wait_between_pages(parsed.hostname)
        current = url
        title, text, links = "", "", []
        with httpx.Client(timeout=self.timeout, transport=self.transport,
                          headers={"User-Agent": self.user_agent},
                          follow_redirects=False) as client:
            for _ in range(6):
                host = urlparse(current).hostname or ""
                assert_public_host(host, self.resolver)
                with client.stream("GET", current) as resp:
                    if resp.status_code in {301, 302, 303, 307, 308}:
                        location = resp.headers.get("location")
                        if not location:
                            break
                        current = urljoin(current, location)
                        continue
                    if resp.status_code >= 400:
                        raise RuntimeError(f"HTTP {resp.status_code} pour la page lue")
                    chunks: list[bytes] = []
                    total = 0
                    for chunk in resp.iter_bytes():
                        total += len(chunk)
                        if total > self.max_bytes:
                            raise PageTooLarge(f"page > {self.max_bytes} octets")
                        chunks.append(chunk)
                    html = b"".join(chunks).decode(resp.encoding or "utf-8", errors="replace")
                    title, text = extract_text(html)
                    links = extract_links(html, current)
                    break
            else:
                raise RuntimeError("trop de redirections")
        self._pages_read += 1
        return PageText(url=url, final_url=current, title=title, text=text,
                        content_hash=content_hash_of(text), size_bytes=len(text.encode()),
                        links=links)


def read_pages(reader: LightReader, urls: list[str]) -> list[PageText]:
    """Jusqu'à 5 pages par ferme, dans l'ordre fourni."""
    pages = []
    for url in urls[: reader.max_pages]:
        pages.append(reader.read(url))
    return pages
