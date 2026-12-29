"""Lecture web (robots.txt, IP privées, limites) et client IA (04 §17-2)."""
from __future__ import annotations

import httpx
import pytest

from automation.core.quota_manager import PausedQuota, QuotaManager
from automation.core.settings import Settings
from automation.intelligence.llm_client import AiUnavailable, LlmClient
from automation.reading.light_reader import (
    LightReader, PageTooLarge, PrivateAddressBlocked, RobotsDisallowed, extract_text,
)
from automation.reading.robots_txt import RobotsCache, is_allowed
from tests.conftest import make_output, page_html

PUBLIC = lambda host: ["93.184.216.34"]  # noqa: E731 - résolveur fictif public
PRIVATE = lambda host: ["10.0.0.5"]  # noqa: E731


def test_robots_txt_respecte():
    robots = "User-Agent: *\nDisallow: /prive/\n"
    assert is_allowed("https://exemple.invalid/animaux", robots, "EUGrassProducersBot")
    assert not is_allowed("https://exemple.invalid/prive/x", robots, "EUGrassProducersBot")


def test_ip_privee_refusee_des_la_premiere_page():
    transport = httpx.MockTransport(lambda req: httpx.Response(200, text=page_html("ok")))
    reader = LightReader(resolver=PRIVATE, transport=transport, delay_between_pages=0,
                         robots_cache=RobotsCache(fetcher=lambda u: None))
    with pytest.raises(PrivateAddressBlocked):
        reader.read("https://interne-fictif.invalid/page")


def test_ip_privee_refusee_apres_redirection():
    def handler(req):
        return httpx.Response(302, headers={"Location": "https://interne.invalid/cible"})
    transport = httpx.MockTransport(handler)

    def resolver(host):
        return ["93.184.216.34"] if host != "interne.invalid" else ["192.168.1.10"]

    reader = LightReader(resolver=resolver, transport=transport, delay_between_pages=0,
                         robots_cache=RobotsCache(fetcher=lambda u: None))
    with pytest.raises(PrivateAddressBlocked):
        reader.read("https://public-fictif.invalid/redirige")


def test_robots_interdit_refuse_la_lecture():
    transport = httpx.MockTransport(lambda req: httpx.Response(200, text=page_html("ok")))
    cache = RobotsCache(fetcher=lambda u: "User-Agent: *\nDisallow: /\n")
    reader = LightReader(resolver=PUBLIC, transport=transport, delay_between_pages=0,
                         robots_cache=cache)
    with pytest.raises(RobotsDisallowed):
        reader.read("https://exemple.invalid/page")


def test_limite_5_mo_timeout_et_hash():
    big = "x" * (6 * 1024 * 1024)
    transport = httpx.MockTransport(lambda req: httpx.Response(200, text=page_html(big)))
    reader = LightReader(resolver=PUBLIC, transport=transport, delay_between_pages=0,
                         robots_cache=RobotsCache(fetcher=lambda u: None))
    assert reader.timeout == 20.0
    with pytest.raises(PageTooLarge):
        reader.read("https://exemple.invalid/grosse-page")


def test_extraction_texte_et_empreinte():
    title, text = extract_text(page_html("Du foin et de l'herbe.", "Ma Ferme"))
    assert title == "Ma Ferme"
    assert "foin" in text
    transport = httpx.MockTransport(
        lambda req: httpx.Response(200, text=page_html("Texte fictif de ferme.")))
    reader = LightReader(resolver=PUBLIC, transport=transport, delay_between_pages=0,
                         robots_cache=RobotsCache(fetcher=lambda u: None))
    page = reader.read("https://exemple.invalid/accueil")
    assert len(page.content_hash) == 64
    assert "Texte fictif" in page.text


def test_max_5_pages_par_ferme():
    transport = httpx.MockTransport(
        lambda req: httpx.Response(200, text=page_html("Texte.")))
    reader = LightReader(resolver=PUBLIC, transport=transport, delay_between_pages=0,
                         max_pages=5, robots_cache=RobotsCache(fetcher=lambda u: None))
    for i in range(5):
        reader.read(f"https://exemple.invalid/p{i}")
    with pytest.raises(RuntimeError):
        reader.read("https://exemple.invalid/p6")


def test_crawl4ai_seuil_200_caracteres():
    from automation.reading.crawl4ai_reader import needs_heavy_reader
    assert needs_heavy_reader("court")
    assert not needs_heavy_reader("x" * 250)


# --- client IA --------------------------------------------------------------
def _settings(**kw):
    base = dict(gemini_api_key="cle-gemini-fictive", groq_api_key="cle-groq-fictive",
                openrouter_api_key="cle-or-fictive")
    base.update(kw)
    return Settings(**base)


def _gemini_payload(output_dict):
    import json
    return {"candidates": [{"content": {"parts": [{"text": json.dumps(output_dict)}]}}]}


def _openai_payload(output_dict):
    import json
    return {"choices": [{"message": {"content": json.dumps(output_dict)}}]}


def test_429_gemini_bascule_sur_groq():
    good = make_output("texte").model_dump()
    calls = {"gemini": 0, "groq": 0}

    def handler(req):
        if "generativelanguage" in str(req.url):
            calls["gemini"] += 1
            return httpx.Response(429, json={"error": "quota"})
        calls["groq"] += 1
        return httpx.Response(200, json=_openai_payload(good))

    client = LlmClient(_settings(), QuotaManager(),
                       transport=httpx.MockTransport(handler))
    output, provider = client.qualify("texte", "https://exemple.invalid/")
    assert provider.name == "GROQ"
    assert output.proposed_case == "A"


def test_panne_toutes_les_ia_pause_sans_statut():
    def handler(req):
        return httpx.Response(503, text="hors service")
    client = LlmClient(_settings(), QuotaManager(),
                       transport=httpx.MockTransport(handler))
    with pytest.raises(AiUnavailable):
        client.qualify("texte", "https://exemple.invalid/")


def test_temperature_zero_et_json_strict_avec_retry():
    good = make_output("texte").model_dump()
    seen_bodies = []
    state = {"n": 0}

    def handler(req):
        import json as _json
        body = _json.loads(req.content)
        seen_bodies.append(body)
        state["n"] += 1
        if state["n"] == 1:
            return httpx.Response(200, json={"candidates": [{"content": {
                "parts": [{"text": "{pas du json"}]}}]})
        return httpx.Response(200, json=_gemini_payload(good))

    client = LlmClient(_settings(), QuotaManager(),
                       transport=httpx.MockTransport(handler))
    output, provider = client.qualify("texte", "https://exemple.invalid/")
    assert provider.name == "GEMINI"
    assert all(b["generationConfig"]["temperature"] == 0 for b in seen_bodies)
    assert all("tools" not in b for b in seen_bodies)  # aucune recherche web


def test_anonymisation_avant_envoi_ia():
    captured = {}

    def handler(req):
        captured["body"] = req.content.decode()
        return httpx.Response(200, json=_gemini_payload(make_output("t").model_dump()))

    client = LlmClient(_settings(), QuotaManager(),
                       transport=httpx.MockTransport(handler))
    client.qualify("Écrire à Jean Fictif contact@reel-fictif.invalid ou au "
                   "01 02 03 04 05", "https://exemple.invalid/",
                   names_to_anonymize=["Jean Fictif"])
    assert "@reel-fictif.invalid" not in captured["body"]
    assert "01 02 03 04 05" not in captured["body"]


def test_paid_fallbacks_interdit():
    with pytest.raises(ValueError):
        Settings(allow_paid_fallbacks=True)


def test_quota_epuise_paused_quota():
    qm = QuotaManager()
    with pytest.raises(PausedQuota) as exc:
        for _ in range(50):
            qm.ensure("OPENROUTER", "REQUESTS")
    assert exc.value.code == "PAUSED_QUOTA"
