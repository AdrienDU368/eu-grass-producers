"""Lecture Crawl4AI si le texte léger est vide ou < 200 caractères (04 §6.2).

Import paresseux : crawl4ai n'est installé que si une page en a besoin.
"""
from __future__ import annotations

from .light_reader import PageText, content_hash_of

MIN_TEXT_LENGTH = 200


class ReaderUnavailable(Exception):
    pass


def needs_heavy_reader(text: str) -> bool:
    return len(text.strip()) < MIN_TEXT_LENGTH


def read_with_crawl4ai(url: str, *, user_agent: str = "") -> PageText:
    try:
        from crawl4ai import AsyncWebCrawler  # import paresseux
    except Exception as exc:  # module absent ou navigateur non installé
        raise ReaderUnavailable("Crawl4AI indisponible") from exc

    import asyncio

    async def _run() -> str:
        async with AsyncWebCrawler() as crawler:
            result = await crawler.arun(url=url)
            return getattr(result, "markdown", "") or getattr(result, "cleaned_html", "") or ""

    text = asyncio.run(_run())
    return PageText(url=url, final_url=url, title="", text=text,
                    content_hash=content_hash_of(text), size_bytes=len(text.encode()))


def read_page_with_fallback(reader, url: str, *, firecrawl_reader=None) -> PageText:
    """Léger d'abord, Crawl4AI si < 200 car., puis Firecrawl (quota) en dernier recours."""
    page = reader.read(url)
    if not needs_heavy_reader(page.text):
        return page
    try:
        page2 = read_with_crawl4ai(url)
        if not needs_heavy_reader(page2.text):
            return page2
        page = page2
    except ReaderUnavailable:
        pass
    if firecrawl_reader is not None:
        return firecrawl_reader.read(url)
    return page
