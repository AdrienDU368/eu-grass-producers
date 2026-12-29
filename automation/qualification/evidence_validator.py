"""Vérification mot pour mot des citations (R6, 02 §5).

Normalisation : espaces unifiés, apostrophes et guillemets unifiés, aucun mot modifié.
Aucune ressemblance approximative n'est acceptée.
"""
from __future__ import annotations

import unicodedata

from automation.qualification.models import AiOutput, SpeciesAssessment

_TRANSLATION = str.maketrans({
    "‘": "'", "’": "'", "‚": "'", "‛": "'", "`": "'", "´": "'",
    "“": '"', "”": '"', "„": '"', "«": '"', "»": '"', "‹": "'", "›": "'",
    " ": " ", " ": " ",
})


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text or "")
    text = text.translate(_TRANSLATION)
    return " ".join(text.split())


def quote_in_text(quote: str, text: str) -> bool:
    """True si la citation apparaît mot pour mot après normalisation."""
    q = normalize_text(quote)
    if len(q) < 3:
        return False
    return q in normalize_text(text)


class CitationNotVerbatim(Exception):
    """R6 : une citation absente du texte lu jette la réponse de l'IA."""


def _get(obj, field: str):
    """Accès tolérant attribut/clé (les copies Pydantic peuvent contenir des dicts)."""
    return obj.get(field) if isinstance(obj, dict) else getattr(obj, field)


def texts_by_url(output: AiOutput, texts: dict[str, str] | str) -> dict[str, str]:
    if isinstance(texts, str):
        urls = {_get(q, "url") for q in output.quotes} | \
               {_get(d, "url") for d in output.disqualifying_items}
        return {u: texts for u in urls} or {"": texts}
    return texts


def missing_citations(output: AiOutput, texts: dict[str, str] | str) -> list[str]:
    by_url = texts_by_url(output, texts)
    corpus = list(by_url.values())

    def found(quote: str, url: str) -> bool:
        # La citation doit être mot pour mot dans la page indiquée ou, pour une
        # lecture multi-pages, dans l'une des pages réellement lues (R6).
        if quote_in_text(quote, by_url.get(url, "")):
            return True
        return any(quote_in_text(quote, body) for body in corpus)

    missing = []
    for quote in output.quotes:
        if not found(_get(quote, "quote"), _get(quote, "url")):
            missing.append(_get(quote, "quote"))
    for item in output.disqualifying_items:
        if not found(_get(item, "quote"), _get(item, "url")):
            missing.append(_get(item, "quote"))
    return missing


def require_all_citations_valid(output: AiOutput, texts: dict[str, str] | str) -> AiOutput:
    """Lève CitationNotVerbatim si une seule citation est absente (R6)."""
    missing = missing_citations(output, texts)
    if missing:
        raise CitationNotVerbatim(f"{len(missing)} citation(s) introuvable(s) dans le texte lu")
    return output


def clean_output(output: AiOutput, texts: dict[str, str] | str) -> AiOutput:
    """Retire les citations non vérifiées et ramène à UNKNOWN tout fait YES/NO
    sans citation vérifiée le soutenant (02 §1). Copie, sans muter l'entrée."""
    by_url = texts_by_url(output, texts)
    corpus = list(by_url.values())

    def quote_valid(quote: str, url: str) -> bool:
        return quote_in_text(quote, by_url.get(url, "")) or any(
            quote_in_text(quote, body) for body in corpus)

    valid_quotes = [q for q in output.quotes
                    if quote_valid(_get(q, "quote"), _get(q, "url"))]
    valid_items = [d for d in output.disqualifying_items
                   if quote_valid(_get(d, "quote"), _get(d, "url"))]

    def supported(species_code: str | None, fact: str) -> bool:
        return any(fact in _get(q, "supports")
                   and (_get(q, "species_code") in (None, species_code))
                   for q in valid_quotes)

    cleaned_species = []
    for sp in output.species:
        values = {}
        for attr, fact in (
            ("diet_grass_hay_only", "F1"),
            ("no_grain_no_concentrate", "F2"),
            ("covers_whole_life_and_finishing", "F3"),
        ):
            value = getattr(sp, attr)
            if value in {"YES", "NO"} and not supported(sp.species_code, fact):
                value = "UNKNOWN"
            values[attr] = value
        cleaned_species.append(SpeciesAssessment(**{**sp.model_dump(), **values}))
    return output.model_copy(update={
        "quotes": valid_quotes,
        "disqualifying_items": valid_items,
        "species": cleaned_species,
    })
