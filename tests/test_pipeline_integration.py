"""Intégration découverte -> lecture -> qualification -> base, et liens uniques.

Tests sans réseau ni base réelle : la couche base est un double en mémoire.
"""
from __future__ import annotations

from datetime import datetime, timezone

from automation.core.database import InMemoryDatabase
from automation.core.settings import Settings
from automation.email.email_sender import process_pending_magic_links
from automation.email.magic_link import MagicLinkRecord, hash_matches
from automation.qualification.ai_qualifier import QualifiedReading
from automation.qualification.models import AiOutput
from automation.qualification.pipeline import process_candidate
from automation.qualification.rules_engine import QualificationResult
from automation.reading.light_reader import PageText, content_hash_of


def _output(f1="YES", f2="YES", f3="YES", quote="Herbe et foin uniquement, sans céréales, finition comprise"):
    return AiOutput.model_validate({
        "is_eu_livestock_farm": True,
        "farm_name": "Ferme Fictive Integration",
        "source_language": "fr",
        "species": [{
            "species_code": "BOVIN",
            "breeds": ["Test"],
            "diet_grass_hay_only": f1,
            "no_grain_no_concentrate": f2,
            "covers_whole_life_and_finishing": f3,
            "finishing_description": "Finition à l'herbe",
        }],
        "disqualifying_items": [],
        "quotes": [{
            "supports": ["F1", "F2", "F3"],
            "species_code": "BOVIN",
            "quote": quote,
            "url": "https://ferme-fictive.example/",
        }],
        "open_points": [],
        "contradiction": False,
        "proposed_case": "A",
    })


class FakeReader:
    def __init__(self):
        self.reset_calls = 0
        self.max_pages = 5
        text = "Notre ferme fictive élève des bovins. Herbe et foin uniquement, sans céréales, finition comprise."
        self.page = PageText(
            url="https://ferme-fictive.example/",
            final_url="https://ferme-fictive.example/",
            title="Ferme Fictive Integration",
            text=text,
            content_hash=content_hash_of(text),
            size_bytes=len(text.encode()),
            links=["https://ferme-fictive.example/alimentation"],
        )
        self.other = PageText(
            url="https://ferme-fictive.example/alimentation",
            final_url="https://ferme-fictive.example/alimentation",
            title="Alimentation",
            text="Herbe et foin uniquement, sans céréales, finition comprise.",
            content_hash=content_hash_of("alimentation"),
            size_bytes=20,
            links=[],
        )

    def reset_farm(self):
        self.reset_calls += 1

    def read(self, url):
        return self.other if url.endswith("/alimentation") else self.page


class FakeQualifier:
    def __init__(self, case, output=None):
        self.case = case
        self.output = output

    def qualify(self, **kwargs):
        result = QualificationResult(self.case, reason=f"CASE_{self.case}", priority_score=90)
        return QualifiedReading(result, self.output if self.output is not None else _output(),
                                "GEMINI", "gemini-test", "hash-a",
                                second_model="GROQ" if self.case == "A" else None)


def _db(*, auto=False):
    db = InMemoryDatabase()
    # 1 suppression, 2 doublon domaine, 3 région, 4 slug libre, 5 insertion fiche, 6 auto_publish
    db.queue_fetchone(None)
    db.queue_fetchone(None)
    db.queue_fetchone({"1": 1})
    db.queue_fetchone(None)
    db.queue_fetchone({"id": 7})
    db.queue_fetchone({"value": auto})
    return db


def test_pipeline_cas_a_enregistre_preuve_sans_publier_par_defaut():
    db = _db(auto=False)
    settings = Settings(max_pages_per_farm=2)
    outcome = process_candidate(db, settings, {"url": "https://ferme-fictive.example/",
                                               "country_code": "FR", "nuts2_code": "FR10"},
                                reader=FakeReader(), qualifier=FakeQualifier("A"))
    assert outcome.action == "CREATED_A" and outcome.producer_id == 7
    sqls = [c[0] for c in db.calls]
    assert any("insert into public.producers" in s for s in sqls)
    assert any("insert into public.evidence" in s for s in sqls)
    assert any("insert into public.ai_readings" in s for s in sqls)
    assert not any("change_status" in str(c) for c in db.calls)


def test_pipeline_cas_b_et_c_transitions():
    db = _db()
    out = process_candidate(db, Settings(max_pages_per_farm=1),
                            {"url": "https://ferme-fictive.example/", "country_code": "FR"},
                            reader=FakeReader(), qualifier=FakeQualifier("B"))
    assert out.action == "CREATED_B"
    assert any("PENDING_EMAIL" in str(c) for c in db.calls)

    db2 = _db()
    out2 = process_candidate(db2, Settings(max_pages_per_farm=1),
                             {"url": "https://ferme-fictive.example/", "country_code": "FR"},
                             reader=FakeReader(), qualifier=FakeQualifier("C"))
    assert out2.action == "CREATED_C"
    assert any("REJECTED" in str(c) for c in db2.calls)


def test_pipeline_panne_ia_aucun_statut_modifie():
    db = InMemoryDatabase()
    db.queue_fetchone(None)
    db.queue_fetchone(None)
    outcome = process_candidate(db, Settings(max_pages_per_farm=1),
                                {"url": "https://ferme-fictive.example/", "country_code": "FR"},
                                reader=FakeReader(),
                                qualifier=FakeQualifier("PAUSE", output=None))
    assert outcome.action == "PAUSE"
    assert not any("insert into public.producers" in c[0] for c in db.calls)
    assert not any("change_status" in c[0] for c in db.calls)


def test_pipeline_suppression_arret_definitif():
    db = InMemoryDatabase()
    db.queue_fetchone({"1": 1})
    outcome = process_candidate(db, Settings(), {"url": "https://ferme-fictive.example/",
                                                 "country_code": "FR"},
                                reader=FakeReader(), qualifier=FakeQualifier("A"))
    assert outcome.reason == "SUPPRESSED"
    assert len(db.calls) == 1


class FakeSender:
    def __init__(self):
        self.links = []

    def send_magic_link(self, **kwargs):
        self.links.append(kwargs)
        return "SENT"


def test_magic_link_hash_seul_et_lien_apres_diese():
    db = InMemoryDatabase()
    db.queue_fetchall([{
        "link_id": 3, "producer_id": 11, "slug": "ferme-fictive",
        "public_email": "fictif@ferme-fictive.invalid", "source_language": "fr",
        "farm_name": "Ferme Fictive", "requests_today": 1,
    }])
    db.queue_fetchone({"id": 3})
    sender = FakeSender()
    settings = Settings(hash_pepper="poivre-de-test", site_url="https://exemple.test")
    summary = process_pending_magic_links(db, sender, settings)
    assert summary["sent"] == 1
    assert len(sender.links) == 1
    link = sender.links[0]["link"]
    assert "/fr/farmer/update/#token=" in link
    token = link.split("#token=")[1].split("&")[0]
    update_call = next(c for c in db.calls if "update public.magic_links" in c[0])
    stored_hash = update_call[1][0]
    assert stored_hash != token
    assert hash_matches(token, MagicLinkRecord(id=3, producer_id=11, token_hash=stored_hash),
                        "poivre-de-test")
