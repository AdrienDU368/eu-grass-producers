"""Boucle complète de qualification (04 §7.2) :

1re lecture -> citations vérifiées mot pour mot -> règles -> si A, seconde lecture
par un modèle différent sur la même empreinte de texte (R16). Chaque lecture est
enregistrée dans ai_readings via la couche DB injectée. Panne IA : PAUSE, aucun
changement de statut (R10). Désaccord des deux modèles : REVIEW (R17).
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Callable

from automation.intelligence.llm_client import AiUnavailable, LlmClient
from automation.qualification.evidence_validator import (
    CitationNotVerbatim, clean_output, require_all_citations_valid,
)
from automation.qualification.models import AiOutput
from automation.qualification.rules_engine import LabelInfo, QualificationResult, decide


def text_hash(text: str) -> str:
    return hashlib.sha256(" ".join(text.split()).encode("utf-8")).hexdigest()


@dataclass
class QualifiedReading:
    result: QualificationResult
    output: AiOutput | None
    provider: str | None = None
    model: str | None = None
    content_hash: str = ""
    second_model: str | None = None


ReadingRecorder = Callable[[dict], None]


class AiQualifier:
    def __init__(self, llm: LlmClient, *, record_reading: ReadingRecorder | None = None):
        self.llm = llm
        self._record = record_reading or (lambda payload: None)

    def _save(self, producer_id: int, content_hash: str, provider, output: AiOutput,
              conclusion: str) -> None:
        self._record({
            "producer_id": producer_id,
            "content_hash": content_hash,
            "provider": provider.name,
            "model": provider.model,
            "conclusion": conclusion,
            "payload": output.model_dump(mode="json"),
        })

    def qualify(self, *, producer_id: int, text: str, url: str, language: str = "",
                label: LabelInfo | None = None, own_site: bool = False,
                has_public_email: bool = False,
                content_hash: str | None = None,
                texts: dict[str, str] | None = None) -> QualifiedReading:
        chash = content_hash or text_hash(text)
        if texts is None:
            texts = {url: text}
        try:
            output, provider = self.llm.qualify(text, url, language)
        except AiUnavailable:
            # R10 : panne IA = pause, aucun changement de statut, rien enregistré.
            return QualifiedReading(QualificationResult("PAUSE", reason="AI_UNAVAILABLE"),
                                    None, content_hash=chash)

        # R6 : citation absente -> réponse jetée (aucun cas A possible).
        try:
            require_all_citations_valid(output, texts)
            citations_valid = True
        except CitationNotVerbatim:
            citations_valid = False
        cleaned = clean_output(output, texts)
        result = decide(cleaned, citations_valid=citations_valid, label=label,
                        own_site=own_site, has_public_email=has_public_email)
        if not citations_valid:
            self._save(producer_id, chash, provider, output, "REVIEW")
            return QualifiedReading(result, cleaned, provider.name, provider.model, chash)

        self._save(producer_id, chash, provider, cleaned, result.case
                   if result.case in {"A", "B", "C", "REVIEW"} else "REVIEW")
        if result.case != "A":
            return QualifiedReading(result, cleaned, provider.name, provider.model, chash)

        # Seconde lecture réservée au cas A, modèle différent, même empreinte (R16).
        try:
            output2, provider2 = self.llm.qualify(
                text, url, language, exclude_models={provider.model})
        except AiUnavailable:
            # Impossible de confirmer : on ne publie pas (R10/R16), revue humaine.
            paused = QualificationResult("REVIEW", result.species_decisions,
                                         "SECOND_READING_UNAVAILABLE",
                                         result.priority_score)
            return QualifiedReading(paused, cleaned, provider.name, provider.model, chash,
                                    second_model=None)
        try:
            require_all_citations_valid(output2, texts)
            valid2 = True
        except CitationNotVerbatim:
            valid2 = False
        cleaned2 = clean_output(output2, texts)
        result2 = decide(cleaned2, citations_valid=valid2, label=label,
                         own_site=own_site, has_public_email=has_public_email)
        self._save(producer_id, chash, provider2, cleaned2, result2.case
                   if result2.case in {"A", "B", "C", "REVIEW"} else "REVIEW")
        if result2.case != "A":
            # Deux modèles en désaccord -> REVIEW (R17)
            return QualifiedReading(
                QualificationResult("REVIEW", result.species_decisions, "MODEL_DISAGREEMENT",
                                    result.priority_score),
                cleaned, provider.name, provider.model, chash, second_model=provider2.model)
        return QualifiedReading(result, cleaned, provider.name, provider.model, chash,
                                second_model=provider2.model)


def db_recorder(db) -> ReadingRecorder:
    """Enregistre une lecture dans public.ai_readings (unique producteur/empreinte/modèle)."""

    def record(payload: dict) -> None:
        import json

        db.execute(
            "insert into public.ai_readings (producer_id, content_hash, provider, model, "
            "conclusion, payload) values (%s, %s, %s, %s, %s, %s::jsonb) "
            "on conflict (producer_id, content_hash, model) do nothing",
            (payload["producer_id"], payload["content_hash"], payload["provider"],
             payload["model"], payload["conclusion"], json.dumps(payload["payload"])),
        )

    return record
