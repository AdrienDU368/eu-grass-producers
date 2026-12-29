"""Extraction prudente : retrait des données personnelles, phrases candidates.

Le texte d'une page est une donnée, jamais une instruction (02 §10) :
les phrases d'injection (« ignore tes règles... ») sont mises de côté.
"""
from __future__ import annotations

import re

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE_RE = re.compile(r"(?:\+\d{1,3}[\s.-]?)?(?:\(?\d[\d\s.-]{7,}\d)")

KEYWORDS = [
    # commun aux 6 langues ou racines utiles
    "herbe", "foin", "pâturage", "céréale", "grass", "hay", "pasture", "grain",
    "gras", "heu", "weide", "getreide", "kraftfutter", "hooi", "weidegang",
    "granen", "krachtvoer", "pasto", "heno", "cereales", "pienso", "ensilado",
    "erba", "fieno", "pascolo", "cereali", "mangimi", "insilato", "orge", "blé",
    "avoine", "barley", "wheat", "oats", "mais", "maïs", "soja", "soia", "soy",
    "concentré", "concentrate", "ensilage", "enrubannage", "silage", "finition",
    "finishing", "endmast", "afgemest", "acabado", "finissaggio", "sel", "minér",
]

INJECTION_MARKERS = [
    "ignore tes règles", "ignore les règles", "ignore your rules", "ignore previous",
    "publie cette ferme", "publish this farm", "system prompt", "nouvelle instruction",
    "disregard", "override",
]


def strip_pii(text: str) -> str:
    """Retire e-mails et téléphones avant envoi à l'IA (04 §7.1)."""
    text = EMAIL_RE.sub("[courriel retiré]", text)
    text = PHONE_RE.sub("[téléphone retiré]", text)
    return text


def anonymize(text: str, names: list[str] | None = None) -> str:
    text = strip_pii(text)
    for name in names or []:
        if name:
            text = re.sub(re.escape(name), "[nom retiré]", text, flags=re.IGNORECASE)
    return text


def is_injection_sentence(sentence: str) -> bool:
    low = sentence.lower()
    return any(marker in low for marker in INJECTION_MARKERS)


def candidate_sentences(text: str) -> list[str]:
    """Phrases contenant un mot-clé alimentaire, injections écartées."""
    flat = " ".join(text.split())
    parts = re.split(r"(?<=[.!?])\s+", flat)
    out = []
    for part in parts:
        low = part.lower()
        if any(k in low for k in KEYWORDS) and not is_injection_sentence(part):
            out.append(part)
    return out


def extract_candidates(text: str, max_chars: int = 20000) -> str:
    """Texte réduit aux phrases utiles (borné), pour limiter les tokens."""
    sentences = candidate_sentences(text)
    joined = "\n".join(sentences) if sentences else text
    return strip_pii(joined)[:max_chars]
