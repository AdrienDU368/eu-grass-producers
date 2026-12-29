"""Requêtes courtes : expression du dictionnaire + espèce + région (04 §5.2)."""
from __future__ import annotations

SPECIES_TERMS = {
    "fr": {"BOVIN": "bœuf", "OVIN": "mouton", "CAPRIN": "chèvre", "AUTRE_HERBIVORE": "herbivore"},
    "en": {"BOVIN": "cattle", "OVIN": "sheep", "CAPRIN": "goat", "AUTRE_HERBIVORE": "herbivore"},
    "de": {"BOVIN": "Rinder", "OVIN": "Schafe", "CAPRIN": "Ziegen", "AUTRE_HERBIVORE": "Herbivore"},
    "nl": {"BOVIN": "rundvee", "OVIN": "schapen", "CAPRIN": "geiten", "AUTRE_HERBIVORE": "herbivoor"},
    "es": {"BOVIN": "bovino", "OVIN": "ovino", "CAPRIN": "caprino", "AUTRE_HERBIVORE": "herbívoro"},
    "it": {"BOVIN": "bovini", "OVIN": "ovini", "CAPRIN": "caprini", "AUTRE_HERBIVORE": "erbivori"},
}

# Dictionnaire de départ (04 §5.3)
STARTER_EXPRESSIONS: dict[str, list[str]] = {
    "fr": ["bœuf 100% herbe sans céréales", "élevage 100 % herbe sans céréales"],
    "de": ["weidefleisch ohne kraftfutter", "ohne Kraftfutter"],
    "nl": ["100% grasgevoerd geen krachtvoer", "100% grasgevoerd zonder krachtvoer", "zonder krachtvoer"],
    "it": ["senza cereali"],
    "es": ["sin piensos"],
    "pl": ["bez zbóż"],
    "en": ["100% grass-fed no grain farm"],
    "pt": ["alimentado a pasto sem cereais"],
    "hu": ["gabona nélkül legeltetett"],
    "hr": ["bez žitarica ispaša"],
    "da": ["græsfodret uden korn"],
    "sl": ["brez žit paša"],
    "sv": ["gräsbete utan spannmål"],
    "lt": ["be grūdų žole šeriami"],
    "lv": ["bez graudiem zāles barība"],
    "ro": ["hrănit cu iarbă fără cereale"],
    "cs": ["bez obilí pastva"],
    "bg": ["без зърно пасищно"],
    "sk": ["bez obilia pastva"],
    "el": ["χωρίς δημητριακά βοσκή"],
    "fi": ["ruoholla ruokittu ilman viljaa"],
    "et": ["rohumaaveis ilma teraviljata"],
}


def expressions_for(language: str) -> list[str]:
    lang = (language or "en").lower()
    return list(STARTER_EXPRESSIONS.get(lang) or STARTER_EXPRESSIONS.get("en") or [])


def build_queries(language: str, species_code: str, region_name: str | None = None,
                  city: str | None = None, expressions: list[str] | None = None,
                  limit: int = 5) -> list[str]:
    """3 à 5 requêtes ciblées, courtes, sans doublon."""
    lang = (language or "en").lower()
    exprs = expressions if expressions is not None else expressions_for(lang)
    species_term = SPECIES_TERMS.get(lang, SPECIES_TERMS["en"]).get(species_code, "")
    place = city or region_name or ""
    queries: list[str] = []
    seen: set[str] = set()
    for expr in exprs:
        parts = [expr, species_term, place]
        query = " ".join(p for p in parts if p).strip()
        query = " ".join(query.split())[:120]
        key = query.lower()
        if query and key not in seen:
            seen.add(key)
            queries.append(query)
    return queries[: max(3, min(5, limit))]
