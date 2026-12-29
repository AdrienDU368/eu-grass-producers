"""Fixtures communes — noms manifestement fictifs uniquement (R20)."""
from __future__ import annotations

import pytest

from automation.qualification.models import AiOutput

FAKE_URL = "https://ferme-fictive-exemple.invalid/animaux"
FAKE_URL2 = "https://ferme-fictive-exemple.invalid/alimentation"
FAKE_EMAIL = "contact@ferme-fictive-exemple.invalid"


def make_species(f1="UNKNOWN", f2="UNKNOWN", f3="UNKNOWN", code="BOVIN"):
    return {
        "species_code": code,
        "breeds": [],
        "diet_grass_hay_only": f1,
        "no_grain_no_concentrate": f2,
        "covers_whole_life_and_finishing": f3,
        "finishing_description": None,
    }


def make_output(text: str, facts=("YES", "YES", "YES"), *, url=FAKE_URL,
                disqualifying=False, contradiction=False, is_farm=True,
                open_points=None, proposed="A") -> AiOutput:
    supports = [f for f, v in zip(("F1", "F2", "F3"), facts) if v == "YES"]
    quotes = []
    if supports:
        quotes.append({"supports": supports, "species_code": "BOVIN",
                       "quote": text, "url": url})
    elif text:
        # sentence citée même si aucun fait ne vaut YES (ex. pâturage seul)
        quotes.append({"supports": ["F1"], "species_code": "BOVIN",
                       "quote": text, "url": url})
    items = []
    if disqualifying:
        items.append({"item": "CEREALES", "species_code": "BOVIN",
                      "quote": text, "url": url})
    return AiOutput.model_validate({
        "is_eu_livestock_farm": is_farm,
        "farm_name": "Ferme Fictive Exemple",
        "source_language": "fr",
        "species": [make_species(*facts)],
        "disqualifying_items": items,
        "quotes": quotes,
        "open_points": open_points or [],
        "contradiction": contradiction,
        "proposed_case": proposed,
    })


@pytest.fixture
def fake_url():
    return FAKE_URL


def page_html(body: str, title: str = "Ferme fictive") -> str:
    return (f"<html><head><title>{title}</title></head>"
            f"<body><main><p>{body}</p></main></body></html>")
