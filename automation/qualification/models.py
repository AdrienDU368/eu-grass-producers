"""Modèles Pydantic alignés sur db/migrations/0001_init.sql et site/src/types/producer.ts.

La sortie JSON de l'IA (02 §10) est stricte : tout champ manquant ou supplémentaire
invalide la réponse (R5, R6).
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ProducerStatus = Literal["CANDIDATE", "PENDING_EMAIL", "PUBLISHED", "REJECTED", "SUSPENDED"]
ValidationMode = Literal["EXPLICIT_WEB_PROOF", "EMAIL_CONFIRMED", "STRICT_LABEL_CERTIFIED"]
SpeciesCode = Literal["BOVIN", "OVIN", "CAPRIN", "AUTRE_HERBIVORE"]
ProductCode = Literal["VIANDE", "LAIT", "FROMAGE", "AUTRE_PRODUIT"]
GrainPolicy = Literal["STRICTLY_FORBIDDEN", "TOLERATED_OR_ALLOWED", "UNKNOWN"]
EmailVerdict = Literal["CONFIRMED_100_GRASS", "USES_GRAIN_REJECTED", "AMBIGUOUS_NEEDS_HUMAN"]
QueueStatus = Literal["TODO", "IN_PROGRESS", "COMPLETED"]
TriState = Literal["YES", "NO", "UNKNOWN"]
QualificationCase = Literal["A", "B", "C", "REVIEW"]
FarmingMode = Literal[
    "PATURAGE_TOUTE_ANNEE", "PATURAGE_SAISONNIER", "PATURAGE_TOURNANT", "PRAIRIE_PERMANENTE"
]
FarmStayType = Literal["CHAMBRE_HOTES", "GITE", "CAMPING"]
LocationSource = Literal["NOMINATIM", "ADMIN", "SOURCE"]
FeedbackKind = Literal[
    "CRITERIA_BREACH", "CLOSED", "CORRECTION", "DIET_CHANGE", "NEW_PRODUCER",
    "REGISTER_MY_FARM", "PROFILE_DELETION", "REEVALUATION", "IDEA",
]
FeedbackState = Literal["NEW", "IN_REVIEW", "ACCEPTED", "REFUSED", "SPAM", "DUPLICATE"]
DisqualifyingItemKind = Literal["CEREALES", "MAIS", "SOJA", "CONCENTRES", "PULPES", "AUTRE"]
OpenPoint = Literal["COMPLEMENT_A_PRECISER", "FERME_MIXTE"]
SupportedFact = Literal["F1", "F2", "F3"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SpeciesAssessment(StrictModel):
    species_code: SpeciesCode
    breeds: list[str]
    diet_grass_hay_only: TriState
    no_grain_no_concentrate: TriState
    covers_whole_life_and_finishing: TriState
    finishing_description: str | None


class DisqualifyingItem(StrictModel):
    item: DisqualifyingItemKind
    species_code: SpeciesCode | None
    quote: str
    url: str


class Quote(StrictModel):
    supports: list[SupportedFact] = Field(min_length=1)
    species_code: SpeciesCode | None
    quote: str
    url: str


class AiOutput(StrictModel):
    """Réponse JSON exacte exigée de l'IA (02 §10)."""

    is_eu_livestock_farm: bool
    farm_name: str | None
    source_language: str
    species: list[SpeciesAssessment]
    disqualifying_items: list[DisqualifyingItem]
    quotes: list[Quote]
    open_points: list[OpenPoint]
    contradiction: bool
    proposed_case: QualificationCase

    @field_validator("source_language")
    @classmethod
    def _language_code(cls, value: str) -> str:
        code = value.strip().lower()
        if not (2 <= len(code) <= 5) or not code.isalpha():
            raise ValueError("source_language doit être un code de langue")
        return code


# Alias pratique pour les imports.
AIQualificationOutput = AiOutput


class EvidenceRecord(BaseModel):
    """Ligne de public.evidence."""

    id: int | None = None
    producer_id: int
    kind: ValidationMode
    species_code: SpeciesCode | None = None
    supports: list[SupportedFact] = Field(min_length=1)
    source_url: str | None = None
    quote: str = Field(min_length=3, max_length=1000)
    quote_language: str
    verified_verbatim: bool = False
    content_hash: str | None = None
    label_id: int | None = None
    collected_at: datetime | None = None
    last_confirmed_at: datetime | None = None
    revoked_at: datetime | None = None


class ProducerRecord(BaseModel):
    """Champs de public.producers utiles aux robots (sous-ensemble tolérant)."""

    model_config = ConfigDict(extra="allow")

    id: int | None = None
    slug: str | None = None
    farm_name: str
    normalized_name: str | None = None
    country_code: str
    nuts2_code: str | None = None
    commune: str | None = None
    postal_code: str | None = None
    address: str | None = None
    location_source: LocationSource | None = None
    website_url: str | None = None
    website_domain: str | None = None
    website_content_hash: str | None = None
    public_email: str | None = None
    public_phone: str | None = None
    email_source_url: str | None = None
    source_language: str | None = None
    species: list[SpeciesCode] = Field(default_factory=list)
    species_other: str | None = None
    breeds: list[str] = Field(default_factory=list)
    products: list[ProductCode] = Field(default_factory=list)
    products_other: str | None = None
    diet_details: str | None = None
    grazing_practices: str | None = None
    farming_modes: list[FarmingMode] = Field(default_factory=list)
    finishing_protocol: str | None = None
    direct_sale: TriState = "UNKNOWN"
    online_order: TriState = "UNKNOWN"
    delivery: TriState = "UNKNOWN"
    farm_stay: TriState = "UNKNOWN"
    farm_stay_types: list[FarmStayType] = Field(default_factory=list)
    validation_mode: ValidationMode | None = None
    status: ProducerStatus = "CANDIDATE"
    status_reason: str | None = None
    review_required: bool = False
    review_reason: str | None = None
    priority_score: int = Field(default=0, ge=0, le=100)
    dead_link_strikes: int = 0
    last_strike_month: date | None = None
    last_verified_at: datetime | None = None
    last_audit_attempt_at: datetime | None = None
    last_written_confirmation_at: datetime | None = None
    discovery_source: str | None = None
    published_at: datetime | None = None


class PublicProducerDetail(BaseModel):
    """Ligne de export.public_producers avec preuves (usage export / site)."""

    model_config = ConfigDict(extra="allow")

    id: int
    slug: str
    farm_name: str
    country_code: str
    nuts2_code: str | None = None
    region_name: str | None = None
    commune: str | None = None
    postal_code: str | None = None
    address: str | None = None
    lat: float | None = None
    lng: float | None = None
    website_url: str | None = None
    public_email: str | None = None
    public_phone: str | None = None
    source_language: str | None = None
    species: list[SpeciesCode] = Field(default_factory=list)
    species_other: str | None = None
    breeds: list[str] = Field(default_factory=list)
    products: list[ProductCode] = Field(default_factory=list)
    products_other: str | None = None
    diet_details: str | None = None
    grazing_practices: str | None = None
    farming_modes: list[FarmingMode] = Field(default_factory=list)
    finishing_protocol: str | None = None
    direct_sale: TriState = "UNKNOWN"
    online_order: TriState = "UNKNOWN"
    delivery: TriState = "UNKNOWN"
    delivery_info: str | None = None
    sales_points: list[dict] = Field(default_factory=list)
    opening_hours: str | None = None
    stock_out_until: date | None = None
    farm_stay: TriState = "UNKNOWN"
    farm_stay_types: list[FarmStayType] = Field(default_factory=list)
    farm_stay_url: str | None = None
    translations: dict = Field(default_factory=dict)
    validation_mode: ValidationMode
    last_verified_at: datetime | None = None
    last_written_confirmation_at: datetime | None = None
    published_at: datetime | None = None
    evidence: list[dict] = Field(default_factory=list)
