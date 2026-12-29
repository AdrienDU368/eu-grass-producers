"""04 §17 points 2 et 8 : 429 par service, aucun e-mail/téléphone dans les journaux."""
from __future__ import annotations

import logging

import httpx
import pytest

from automation.core.quota_manager import QuotaManager
from automation.core.settings import Settings
from automation.discovery.search_engines import (
    BrightDataEngine, ExaEngine, SearchRouter, TavilyEngine,
)
from automation.intelligence.llm_client import LlmClient
from automation.reading.firecrawl_reader import FirecrawlReader
from tests.conftest import FAKE_EMAIL, make_output

PHONE = "06 12 34 56 78"  # numéro manifestement fictif de test


def test_429_moteurs_bascule_gratuite():
    def handler(req):
        if "brightdata" in str(req.url):
            return httpx.Response(429, json={})
        if "exa" in str(req.url):
            return httpx.Response(200, json={"results": [
                {"url": "https://exemple.invalid/ferme", "title": "Ferme fictive"}]})
        return httpx.Response(404, json={})

    quota = QuotaManager()
    router = SearchRouter([
        BrightDataEngine("cle-fictive", quota, transport=httpx.MockTransport(handler)),
        ExaEngine("cle-fictive", quota, transport=httpx.MockTransport(handler)),
        TavilyEngine("cle-fictive", quota, transport=httpx.MockTransport(handler)),
    ])
    hits = router.search("sans céréales")
    assert hits and hits[0].engine == "EXA"
    assert quota.blocked_until.get("BRIGHT_DATA") is not None


def test_quota_moteur_epuise_bascule_suivant():
    quota = QuotaManager()
    for _ in range(36):
        assert quota.reserve("EXA", "SEARCHES", 1)
    assert quota.reserve("EXA", "SEARCHES", 1) is False  # plafond journalier atteint

    def handler(req):
        return httpx.Response(200, json={"results": [
            {"url": "https://exemple.invalid/x"}]})

    router = SearchRouter([
        ExaEngine("cle-fictive", quota, transport=httpx.MockTransport(handler)),
        TavilyEngine("cle-fictive", quota, transport=httpx.MockTransport(handler)),
    ])
    hits = router.search("test")
    assert hits[0].engine == "TAVILY"


def test_firecrawl_25_par_jour_via_quota():
    quota = QuotaManager()
    for _ in range(25):
        assert quota.reserve("FIRECRAWL", "PAGES", 1)
    transport = httpx.MockTransport(
        lambda req: httpx.Response(200, json={"data": {"markdown": "texte fictif"}}))
    reader = FirecrawlReader("cle-fictive", quota.reserve, transport=transport,
                             resolver=lambda host: ["93.184.216.34"])
    with pytest.raises(RuntimeError, match="PAUSED_QUOTA"):
        reader.read("https://exemple.invalid/page")


def test_journaux_sans_email_ni_telephone():
    """Les robots journalisent des ids numériques : jamais d'adresse réelle."""
    records = []

    class Handler(logging.Handler):
        def emit(self, record):
            records.append(record.getMessage())

    logger = logging.getLogger("emails")
    handler = Handler()
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    try:
        from automation.email.reply_processor import process_replies, ParsedReply
        reply = ParsedReply(message_id="m-fictif", sender=FAKE_EMAIL,
                            subject="[Ref: #EGP-8]",
                            body=f"Non, jamais de céréales. Tél {PHONE}",
                            cleaned=f"Non, jamais de céréales. Tél {PHONE}")
        process_replies([reply])
    finally:
        logger.removeHandler(handler)
    joined = "\n".join(records)
    assert FAKE_EMAIL not in joined
    assert PHONE not in joined
    assert "id=8" in joined


def test_search_engines_ordre_bright_exa_tavily():
    quota = QuotaManager()
    engines = [BrightDataEngine("k", quota), ExaEngine("k", quota), TavilyEngine("k", quota)]
    assert [e.name for e in engines] == ["BRIGHT_DATA", "EXA", "TAVILY"]
    assert engines[0].per_run_cap == 32


def test_llm_ordre_fournisseurs():
    settings = Settings(gemini_api_key="k", groq_api_key="k", openrouter_api_key="k")
    client = LlmClient(settings, QuotaManager())
    assert [p.name for p in client.providers] == ["GEMINI", "GROQ", "OPENROUTER"]
    assert client.providers[1].model.endswith("gpt-oss-120b")
