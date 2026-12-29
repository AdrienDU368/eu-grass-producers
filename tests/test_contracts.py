"""Contrats : AiOutput strict, cohérence enums SQL/TS/Pydantic, seed NUTS2."""
from __future__ import annotations

import csv
import re
from collections import Counter
from pathlib import Path

import pytest
from pydantic import ValidationError

from automation.qualification import models
from automation.qualification.models import AiOutput
from tests.conftest import make_output

ROOT = Path(__file__).resolve().parent.parent

EXPECTED_COUNTS = {
    "DE": 38, "FR": 27, "IT": 21, "ES": 19, "PL": 17, "GR": 13, "NL": 12,
    "BE": 11, "AT": 9, "PT": 9, "CZ": 8, "HU": 8, "RO": 8, "SE": 8, "BG": 6,
    "DK": 5, "FI": 5, "HR": 4, "SK": 4, "IE": 3, "LT": 2, "SI": 2, "CY": 1,
    "EE": 1, "LU": 1, "LV": 1, "MT": 1,
}


def _valid_payload():
    return make_output("Herbe et foin uniquement, aucune céréale, finition comprise.").model_dump()


def test_ai_output_rejette_champ_manquant():
    payload = _valid_payload()
    del payload["contradiction"]
    with pytest.raises(ValidationError):
        AiOutput.model_validate(payload)


def test_ai_output_rejette_champ_supplementaire():
    payload = _valid_payload()
    payload["champ_invente"] = "oui"
    with pytest.raises(ValidationError):
        AiOutput.model_validate(payload)


def test_ai_output_nested_strict():
    payload = _valid_payload()
    payload["species"][0]["extra"] = 1
    with pytest.raises(ValidationError):
        AiOutput.model_validate(payload)


def _ts_literals(type_name: str) -> set[str]:
    ts = (ROOT / "site" / "src" / "types" / "producer.ts").read_text(encoding="utf-8")
    m = re.search(rf"export type {type_name} =(.*?);", ts, flags=re.DOTALL)
    assert m, type_name
    return set(re.findall(r"'([A-Z0-9_]+)'", m.group(1)))


def _sql_enum(type_name: str) -> set[str]:
    sql = (ROOT / "db" / "migrations" / "0001_init.sql").read_text(encoding="utf-8")
    m = re.search(rf"create type public\.{type_name} as enum \((.*?)\);", sql)
    assert m, type_name
    return set(re.findall(r"'([A-Z0-9_]+)'", m.group(1)))


def _pydantic_literal(attr: str) -> set[str]:
    return set(models.__dict__[attr].__args__)


@pytest.mark.parametrize("ts_name,sql_name,py_name", [
    ("ProducerStatus", "producer_status", "ProducerStatus"),
    ("ValidationMode", "validation_mode", "ValidationMode"),
    ("SpeciesCode", "species_code", "SpeciesCode"),
    ("ProductCode", "product_code", "ProductCode"),
    ("GrainPolicy", "grain_policy", "GrainPolicy"),
    ("EmailVerdict", "email_verdict", "EmailVerdict"),
    ("QueueStatus", "queue_status", "QueueStatus"),
    ("TriState", "tri_state", "TriState"),
    ("QualificationCase", "qualification_case", "QualificationCase"),
])
def test_enums_coherents(ts_name, sql_name, py_name):
    assert _ts_literals(ts_name) == _sql_enum(sql_name) == _pydantic_literal(py_name)


def test_seed_nuts2_244_lignes_27_pays():
    path = ROOT / "db" / "seed" / "nuts2_2024.csv"
    with path.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 244
    counts = Counter(r["country_code"] for r in rows)
    assert counts == EXPECTED_COUNTS
    assert len(counts) == 27
    codes = [r["nuts2_code"] for r in rows]
    assert len(set(codes)) == 244
    # Grèce : code pays GR, codes régionaux EL...
    greek = [r for r in rows if r["country_code"] == "GR"]
    assert all(r["nuts2_code"].startswith("EL") for r in greek)
    assert all(re.fullmatch(r"[A-Z]{2}[A-Z0-9]{2}", r["nuts2_code"]) for r in rows)
    assert all(r["languages"] for r in rows)


def test_regions_meme_source_que_seed():
    seed = ROOT / "db" / "seed" / "nuts2_2024.csv"
    data = ROOT / "site" / "src" / "data" / "regions.json"
    if not data.exists():
        pytest.skip("regions.json pas encore généré (lot site)")
    import json
    regions = json.loads(data.read_text(encoding="utf-8"))
    with seed.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(regions) == len(rows) == 244
    assert {r["nuts2_code"] for r in regions} == {r["nuts2_code"] for r in rows}
