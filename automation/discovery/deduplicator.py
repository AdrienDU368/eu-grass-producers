"""Déduplication avant toute lecture (04 §6.1), dans l'ordre prescrit.

Ordre : domaine en suppression_list (arrêt définitif) ; même site ; même e-mail ;
même nom normalisé dans la même commune ; puis < 200 m après géocodage (signalement).
"""
from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from dataclasses import dataclass, field

from automation.core.database import hash_value

# domaines publics (plateformes partagées) : le domaine registre ne suffit pas
SHARED_PLATFORMS = {"facebook.com", "instagram.com", "wixsite.com", "webador.fr",
                    "business.site", "google.com", "sitew.com"}


def normalize_name(name: str) -> str:
    text = unicodedata.normalize("NFKD", (name or "").lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    return " ".join(text.split())


def registered_domain(url_or_domain: str) -> str:
    """Domaine d'enregistrement approximatif ; vide si plateforme partagée."""
    value = (url_or_domain or "").strip().lower()
    value = re.sub(r"^https?://", "", value)
    value = value.split("/")[0].split(":")[0]
    parts = [p for p in value.split(".") if p]
    if len(parts) < 2:
        return value
    domain = ".".join(parts[-2:])
    if domain in SHARED_PLATFORMS or ".".join(parts[-3:]) in SHARED_PLATFORMS:
        return ""
    return domain


def domain_hash(url_or_domain: str, pepper: str | None = None) -> str:
    return hash_value(registered_domain(url_or_domain), pepper)


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


@dataclass
class Candidate:
    name: str = ""
    url: str = ""
    email: str | None = None
    commune: str | None = None
    country_code: str = ""
    lat: float | None = None
    lng: float | None = None
    existing_id: int | None = None  # fiche déjà connue à rattacher
    nuts2_code: str | None = None
    language: str | None = None
    species_code: str | None = None
    queue_id: int | None = None

    @property
    def normalized_name(self) -> str:
        return normalize_name(self.name)

    @property
    def domain(self) -> str:
        return registered_domain(self.url)


@dataclass
class ExistingProducer:
    id: int
    normalized_name: str = ""
    commune: str | None = None
    country_code: str = ""
    domain: str = ""
    email_hash: str = ""
    lat: float | None = None
    lng: float | None = None
    status: str = "CANDIDATE"


@dataclass
class DedupResult:
    duplicate: bool
    reason: str = ""
    existing_id: int | None = None
    nearby: bool = False  # < 200 m : revue humaine pour doublon possible


class Deduplicator:
    def __init__(self, existing: list[ExistingProducer] | None = None,
                 suppressed_domain_hashes: set[str] | None = None,
                 pepper: str | None = None):
        self.existing = list(existing or [])
        self.suppressed = set(suppressed_domain_hashes or set())
        self.pepper = pepper

    @classmethod
    def from_db(cls, db, pepper: str | None = None) -> "Deduplicator":
        rows = db.fetchall(
            "select id, normalized_name, commune, country_code, website_domain, "
            "public_email, status from public.producers"
        )
        existing = []
        for r in rows:
            existing.append(ExistingProducer(
                id=r["id"], normalized_name=r.get("normalized_name") or "",
                commune=r.get("commune"), country_code=r.get("country_code") or "",
                domain=r.get("website_domain") or "",
                email_hash=hash_value(r["public_email"], pepper) if r.get("public_email") else "",
                status=r.get("status") or "CANDIDATE"))
        suppressed = {r["value_hash"] for r in db.fetchall(
            "select value_hash from public.suppression_list where kind = 'DOMAIN'")}
        return cls(existing, suppressed, pepper)

    def check(self, cand: Candidate) -> DedupResult:
        # 1. domaine en suppression -> arrêt définitif, jamais lu
        if cand.domain and domain_hash(cand.domain, self.pepper) in self.suppressed:
            return DedupResult(True, "SUPPRESSED_DOMAIN")
        email_hash = hash_value(cand.email, self.pepper) if cand.email else ""
        for ex in self.existing:
            # 2. même site
            if cand.domain and ex.domain and cand.domain == ex.domain:
                return DedupResult(True, "SAME_DOMAIN", ex.id)
            # 3. même e-mail
            if email_hash and ex.email_hash and email_hash == ex.email_hash:
                return DedupResult(True, "SAME_EMAIL", ex.id)
            # 4. même nom normalisé dans la même commune
            if (cand.normalized_name and ex.normalized_name == cand.normalized_name
                    and cand.commune and ex.commune
                    and cand.commune.strip().lower() == ex.commune.strip().lower()
                    and cand.country_code == ex.country_code):
                return DedupResult(True, "SAME_NAME_COMMUNE", ex.id)
        # 5. moins de 200 m -> signaler (revue humaine), pas un rejet automatique
        if cand.lat is not None and cand.lng is not None:
            for ex in self.existing:
                if ex.lat is not None and ex.lng is not None:
                    if haversine_m(cand.lat, cand.lng, ex.lat, ex.lng) < 200:
                        return DedupResult(False, "NEARBY_200M", ex.id, nearby=True)
        return DedupResult(False, "", cand.existing_id)

    def filter_new(self, candidates: list[Candidate]) -> list[Candidate]:
        """Exclut les doublons et les fiches REJECTED (jamais relues auto)."""
        out, seen_urls = [], set()
        for cand in candidates:
            result = self.check(cand)
            if result.duplicate:
                continue
            if cand.url in seen_urls:
                continue
            seen_urls.add(cand.url)
            out.append(cand)
        return out
