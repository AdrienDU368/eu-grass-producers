"""Traitement complet d'un candidat découvert (04 §2, §6, §7).

Déduplication -> lecture (5 pages max) -> IA (double lecture si A) -> citations
vérifiées mot pour mot -> règles -> enregistrement. Respecte R1–R20 :
aucune publication automatique si `auto_publish_enabled` vaut false, aucun
statut modifié si l'IA est indisponible (R10), aucune donnée personnelle en
journal. Les journaux ne contiennent que des identifiants numériques.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlparse

from automation.core.database import hash_value
from automation.discovery.deduplicator import SHARED_PLATFORMS, normalize_name, registered_domain
from automation.intelligence.evidence_extractor import EMAIL_RE
from automation.intelligence.llm_client import AiUnavailable, LlmClient
from automation.qualification.ai_qualifier import AiQualifier, db_recorder
from automation.qualification.evidence_validator import clean_output
from automation.qualification.rules_engine import QualificationResult
from automation.reading.crawl4ai_reader import needs_heavy_reader, read_page_with_fallback
from automation.reading.light_reader import LightReader, PageText

log = logging.getLogger("discovery")

PAGE_KEYWORDS = (
    "ferme", "exploitation", "elevage", "élevage", "alimentation", "nutrition",
    "faq", "question", "about", "farm", "cattle", "betrieb", "hof", "futter",
    "voeding", "bedrijf", "explotacion", "ganaderia", "alimentacion", "azienda",
    "allevamento", "azienda-agricola", "chi-siamo", "notre", "uber-uns", "over-ons",
    "sobre", "nosotros", "nos", "finition", "fattening", "mast", "engraissement",
)
MAX_TEXT_BODY = 200_000
NUTS_TO_COUNTRY = {"EL": "GR"}


@dataclass
class PipelineOutcome:
    action: str  # CREATED_A | CREATED_B | CREATED_C | CREATED_REVIEW | SKIPPED | PAUSE | ERROR
    producer_id: int | None = None
    case: str | None = None
    reason: str = ""


def _slugify(name: str) -> str:
    import unicodedata

    text = unicodedata.normalize("NFKD", name or "").lower()
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return (text or "ferme")[:80].strip("-") or "ferme"


def _unique_slug(db, base: str) -> str:
    slug = base
    suffix = 2
    while db.fetchone("select 1 as x from public.producers where slug = %s", (slug,)) is not None:
        slug = f"{base[:74]}-{suffix}"
        suffix += 1
    return slug


def _select_internal_pages(home: PageText, max_extra: int = 4) -> list[str]:
    scored: list[tuple[int, str]] = []
    for link in home.links:
        low = link.lower()
        path = urlparse(link).path.rstrip("/")
        if not path or urlparse(link).path in {"", "/"}:
            continue
        if any(bad in low for bad in (".pdf", ".jpg", ".png", ".zip", "wp-admin", "login", "panier", "cart")):
            continue
        score = 1
        if any(word in path.lower() for word in PAGE_KEYWORDS):
            score = 0
        scored.append((score, link))
    scored.sort(key=lambda item: item[0])
    out, seen = [], set()
    for _, link in scored:
        if link not in seen:
            seen.add(link)
            out.append(link)
        if len(out) >= max_extra:
            break
    return out


def _read_candidate(url: str, settings, *, reader: LightReader | None = None,
                     firecrawl_reader=None) -> list[PageText]:
    reader = reader or LightReader(user_agent=settings.user_agent,
                                   max_pages=settings.max_pages_per_farm)
    reader.reset_farm()
    first = read_page_with_fallback(reader, url, firecrawl_reader=firecrawl_reader)
    pages = [first]
    for link in _select_internal_pages(first, max_extra=max(0, settings.max_pages_per_farm - 1)):
        if len(pages) >= settings.max_pages_per_farm:
            break
        try:
            page = read_page_with_fallback(reader, link, firecrawl_reader=firecrawl_reader)
            if page.text.strip():
                pages.append(page)
        except Exception:
            continue  # page secondaire indisponible : on garde les autres
    return pages


def _country_from_context(country_code: str | None, nuts2_code: str | None) -> str:
    raw = (country_code or (nuts2_code or "")[:2] or "").upper()
    return NUTS_TO_COUNTRY.get(raw, raw)


def _public_email(pages: list[PageText]) -> tuple[str | None, str | None]:
    for page in pages:
        match = EMAIL_RE.search(page.text)
        if match:
            email = match.group(0).strip().strip(".,;:")
            if "@" in email and not email.lower().endswith((".png", ".jpg", ".webp")):
                return email, page.final_url
    return None, None


def _decode_json(value):
    if isinstance(value, str):
        try:
            return json.loads(value)
        except Exception:
            return value
    return value


def process_candidate(db, settings, candidate, *, reader: LightReader | None = None,
                      llm: LlmClient | None = None, qualifier: AiQualifier | None = None,
                      firecrawl_reader=None, now: datetime | None = None) -> PipelineOutcome:
    """Traite un candidat et écrit en base seulement ce qui est permis.

    `candidate` peut être un objet avec url/country_code/nuts2_code/language ou un dict.
    """
    now = now or datetime.now(timezone.utc)

    def cget(name, default=None):
        return candidate.get(name, default) if isinstance(candidate, dict) else getattr(candidate, name, default)

    url = (cget("url") or "").strip()
    if not url.startswith(("http://", "https://")):
        return PipelineOutcome("SKIPPED", reason="BAD_URL")
    host = (urlparse(url).hostname or "").lower()
    if not host:
        return PipelineOutcome("SKIPPED", reason="BAD_URL")
    domain = registered_domain(url)
    pepper = settings.hash_pepper

    # 1) Suppression / déduplication avant toute lecture (04 §6.1)
    if domain:
        if db.fetchone("select 1 as x from public.suppression_list where value_hash = %s",
                       (hash_value(domain, pepper),)) is not None:
            return PipelineOutcome("SKIPPED", reason="SUPPRESSED")
        existing = db.fetchone(
            "select id, status from public.producers where website_domain = %s", (domain,))
        if existing is not None:
            return PipelineOutcome("SKIPPED", producer_id=int(existing["id"]),
                                   reason=f"DUPLICATE_{existing.get('status', '')}")
    else:
        existing = db.fetchone(
            "select id, status from public.producers where website_url = %s", (url,))
        if existing is not None:
            return PipelineOutcome("SKIPPED", producer_id=int(existing["id"]),
                                   reason=f"DUPLICATE_{existing.get('status', '')}")

    # 2) Lecture des pages (5 max, léger puis Crawl4AI puis Firecrawl)
    try:
        pages = _read_candidate(url, settings, reader=reader, firecrawl_reader=firecrawl_reader)
    except Exception:
        return PipelineOutcome("ERROR", reason="READ_FAILED")
    texts = [p.text.strip() for p in pages if p.text.strip()]
    if not texts or sum(len(t) for t in texts) < 50:
        return PipelineOutcome("SKIPPED", reason="EMPTY_TEXT")

    texts_by_url: dict[str, str] = {}
    for page in pages:
        body = page.text[:MAX_TEXT_BODY]
        texts_by_url[page.url] = body
        texts_by_url[page.final_url] = body
    combined = "\n\n".join(f"[Source: {p.final_url}]\n{p.text[:MAX_TEXT_BODY]}"
                           for p in pages if p.text.strip())
    email, email_source_url = _public_email(pages)

    # 3) IA : lecture + règles. En cas de panne, aucun statut ne change (R10).
    pending_readings: list[dict] = []
    if qualifier is None:
        if llm is None:
            from automation.core.quota_manager import quota_manager_for_db
            llm = LlmClient(settings, quota_manager_for_db(db))
        qualifier = AiQualifier(llm, record_reading=lambda payload: pending_readings.append(payload))

    own_site = bool(domain) and domain not in SHARED_PLATFORMS
    language = cget("language") or ""
    try:
        reading = qualifier.qualify(
            producer_id=0, text=combined, url=pages[0].final_url, language=language,
            own_site=own_site, has_public_email=bool(email), texts=texts_by_url)
    except AiUnavailable:
        return PipelineOutcome("PAUSE", reason="AI_UNAVAILABLE")
    result: QualificationResult = reading.result
    output = reading.output

    if result.case == "PAUSE":
        return PipelineOutcome("PAUSE", reason=result.reason or "PAUSE")
    if result.case == "DISCARD" or output is None:
        return PipelineOutcome("SKIPPED", reason=result.reason or "DISCARDED")

    # 4) Identité minimale (R20 : jamais inventée ; nom issu de la source ou de l'IA)
    farm_name = (output.farm_name or "").strip()
    if not farm_name:
        title = (pages[0].title or "").strip()
        farm_name = title.split("|")[0].split(" - ")[0].strip() if title else ""
    if not farm_name:
        return PipelineOutcome("SKIPPED", reason="NO_NAME")

    country = _country_from_context(cget("country_code"), cget("nuts2_code"))
    nuts2 = cget("nuts2_code")
    if nuts2 and db.fetchone("select 1 as x from public.regions where nuts2_code = %s", (nuts2,)) is None:
        nuts2 = None
    species_codes = [sp.species_code for sp in output.species]
    if not species_codes:
        species_codes = ["BOVIN"]

    # 5) Création de la fiche en CANDIDATE (seul statut d'entrée permis par la base)
    slug = _unique_slug(db, _slugify(farm_name))
    source_language = (output.source_language or language or "fr")[:8]
    content_hash = pages[0].content_hash
    finishing = next((sp.finishing_description for sp in output.species
                      if sp.finishing_description), None)
    if result.case == "A" and not finishing:
        finishing = "Finition comprise dans la preuve écrite (voir citation)."
    species_other = "non précisé" if "AUTRE_HERBIVORE" in species_codes else None
    try:
        row = db.fetchone(
            """
            insert into public.producers
              (slug, farm_name, normalized_name, country_code, nuts2_code,
               website_url, website_domain, website_content_hash,
               public_email, email_source_url, source_language,
               species, species_other, finishing_protocol, validation_mode,
               review_required, review_reason, priority_score,
               last_verified_at, last_audit_attempt_at, discovery_source)
            values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s::public.species_code[], %s, %s, %s, %s, %s, %s,
                    %s, %s, %s)
            returning id
            """,
            (slug, farm_name[:300], normalize_name(farm_name), country, nuts2,
             url, domain or None, content_hash,
             email, email_source_url, source_language,
             species_codes, species_other,
             finishing if result.case == "A" else None,
             "EXPLICIT_WEB_PROOF" if result.case == "A" else None,
             result.case == "REVIEW", result.reason if result.case == "REVIEW" else None,
             int(result.priority_score), now, now, "discovery"),
        )
    except Exception:
        log.exception("création fiche impossible (candidat ignoré)")
        return PipelineOutcome("ERROR", reason="INSERT_FAILED")
    producer_id = int(row["id"]) if isinstance(row, dict) else 0

    # 6) Copie des textes lus (une seule fois par empreinte) et lectures IA
    for page in pages:
        body = page.text[:MAX_TEXT_BODY]
        if not body.strip():
            continue
        db.execute(
            "insert into public.evidence_texts (producer_id, source_url, content_hash, body) "
            "values (%s, %s, %s, %s) "
            "on conflict (producer_id, label_id, source_url, content_hash) do nothing",
            (producer_id, page.final_url, page.content_hash, body),
        )
    if not pending_readings and reading.output is not None:
        # Qualificateur injecté (tests ou autre appelant) : on journalise quand même la lecture.
        pending_readings.append({
            "producer_id": producer_id,
            "content_hash": reading.content_hash or content_hash,
            "provider": reading.provider or "UNKNOWN",
            "model": reading.model or reading.provider or "UNKNOWN",
            "conclusion": result.case if result.case in {"A", "B", "C", "REVIEW"} else "REVIEW",
            "payload": reading.output.model_dump(mode="json"),
        })
    for payload in pending_readings:
        payload = {**payload, "producer_id": producer_id}
        try:
            db.execute(
                "insert into public.ai_readings (producer_id, content_hash, provider, model, "
                "conclusion, payload) values (%s, %s, %s, %s, %s, %s::jsonb) "
                "on conflict (producer_id, content_hash, model) do nothing",
                (payload["producer_id"], payload["content_hash"], payload["provider"],
                 payload["model"], payload["conclusion"], json.dumps(payload["payload"])),
            )
        except Exception:
            log.info("lecture IA non enregistrée id=%s", producer_id)

    # 7) Preuves web (cas A uniquement) : citation exacte déjà vérifiée mot pour mot.
    if result.case == "A" and output is not None:
        cleaned = clean_output(output, texts_by_url)
        for q in cleaned.quotes:
            quote_text = q.quote[:1000]
            if len(quote_text) < 3:
                continue
            try:
                db.execute(
                    "insert into public.evidence (producer_id, kind, species_code, supports, "
                    "source_url, quote, quote_language, verified_verbatim, content_hash) "
                    "values (%s, 'EXPLICIT_WEB_PROOF', %s::public.species_code, %s::text[], "
                    "%s, %s, %s, true, %s)",
                    (producer_id, q.species_code, list(q.supports), q.url or url,
                     quote_text, source_language, content_hash),
                )
            except Exception:
                log.info("preuve non enregistrée id=%s", producer_id)

    # 8) Transition selon le cas (la base refuse toute transition interdite)
    try:
        if result.case == "B":
            db.execute("select public.change_status(%s, 'PENDING_EMAIL', %s, 'discovery', 'ROBOT')",
                       (producer_id, result.reason or "CASE_B_GRASS_MENTIONED"))
        elif result.case == "C":
            db.execute("select public.change_status(%s, 'REJECTED', %s, 'discovery', 'ROBOT')",
                       (producer_id, result.reason or "DISQUALIFYING_ITEM"))
        elif result.case == "A":
            # Publication automatique seulement si l'interrupteur est activé ET double lecture R16.
            second_ok = bool(reading.second_model)
            auto = False
            try:
                row_auto = db.fetchone(
                    "select value from public.app_settings where key = 'auto_publish_enabled'")
                value = _decode_json(row_auto["value"]) if row_auto else False
                auto = value is True or value == "true"
            except Exception:
                auto = False
            if auto and second_ok:
                try:
                    db.execute(
                        "select public.change_status(%s, 'PUBLISHED', %s, 'discovery', 'ROBOT')",
                        (producer_id, "CASE_A_DOUBLE_READING"))
                except Exception:
                    log.info("publication automatique refusée id=%s", producer_id)
        elif result.case == "REVIEW":
            db.execute(
                "update public.producers set review_required = true, review_reason = %s where id = %s",
                (result.reason or "AMBIGUOUS", producer_id),
            )
    except Exception:
        log.info("transition impossible id=%s", producer_id)

    action = {"A": "CREATED_A", "B": "CREATED_B", "C": "CREATED_C",
              "REVIEW": "CREATED_REVIEW"}.get(result.case, "CREATED_REVIEW")
    log.info("candidat id=%s cas=%s", producer_id, result.case)
    return PipelineOutcome(action, producer_id=producer_id, case=result.case,
                           reason=result.reason)
