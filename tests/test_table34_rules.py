"""02 §3.4 : chaque ligne du tableau de décision, dans les 6 langues."""
from __future__ import annotations

import pytest

from automation.qualification.evidence_validator import clean_output
from automation.qualification.models import AiOutput
from automation.qualification.rules_engine import LabelInfo, decide
from tests.conftest import FAKE_URL, FAKE_URL2, make_output, make_species

# (texte, F1, F2, F3, cas attendu) par ligne et par langue.
ROWS = {
    "r1": {
        "fr": ("Herbe et foin uniquement, aucune céréale ni concentré, finition comprise.", "YES", "YES", "YES", "A"),
        "en": ("Grass and hay only, no grain or concentrates, finishing included.", "YES", "YES", "YES", "A"),
        "de": ("Nur Gras und Heu, kein Getreide und kein Kraftfutter, Endmast eingeschlossen.", "YES", "YES", "YES", "A"),
        "nl": ("Alleen gras en hooi, geen granen of krachtvoer, inclusief afmesting.", "YES", "YES", "YES", "A"),
        "es": ("Solo pasto y heno, sin cereales ni concentrados, engorde incluido.", "YES", "YES", "YES", "A"),
        "it": ("Solo erba e fieno, nessun cereale né concentrato, finissaggio compreso.", "YES", "YES", "YES", "A"),
    },
    "r2": {
        "fr": ("100 % herbe, sans céréales.", "YES", "YES", "UNKNOWN", "B"),
        "en": ("100% grass-fed, no grain.", "YES", "YES", "UNKNOWN", "B"),
        "de": ("100 % Gras, ohne Getreide.", "YES", "YES", "UNKNOWN", "B"),
        "nl": ("100% grasgevoerd, zonder granen.", "YES", "YES", "UNKNOWN", "B"),
        "es": ("100 % pasto, sin cereales.", "YES", "YES", "UNKNOWN", "B"),
        "it": ("100 % erba, senza cereali.", "YES", "YES", "UNKNOWN", "B"),
    },
    "r3": {
        "fr": ("Élevés au pâturage toute l'année.", "UNKNOWN", "UNKNOWN", "UNKNOWN", "B"),
        "en": ("Raised on pasture all year round.", "UNKNOWN", "UNKNOWN", "UNKNOWN", "B"),
        "de": ("Ganzjährig auf der Weide gehalten.", "UNKNOWN", "UNKNOWN", "UNKNOWN", "B"),
        "nl": ("Het hele jaar op de wei gehouden.", "UNKNOWN", "UNKNOWN", "UNKNOWN", "B"),
        "es": ("Criados en pasto todo el año.", "UNKNOWN", "UNKNOWN", "UNKNOWN", "B"),
        "it": ("Allevati al pascolo tutto l'anno.", "UNKNOWN", "UNKNOWN", "UNKNOWN", "B"),
    },
    "r4": {
        "fr": ("Viande bio nourrie à l'herbe.", "UNKNOWN", "UNKNOWN", "UNKNOWN", "B"),
        "en": ("Organic grass-fed meat.", "UNKNOWN", "UNKNOWN", "UNKNOWN", "B"),
        "de": ("Bio-Weidefleisch.", "UNKNOWN", "UNKNOWN", "UNKNOWN", "B"),
        "nl": ("Biologisch grasgevoerd vlees.", "UNKNOWN", "UNKNOWN", "UNKNOWN", "B"),
        "es": ("Carne ecológica alimentada con pasto.", "UNKNOWN", "UNKNOWN", "UNKNOWN", "B"),
        "it": ("Carne biologica nutrita a erba.", "UNKNOWN", "UNKNOWN", "UNKNOWN", "B"),
    },
    "r5": {
        "fr": ("Grass-fed, finition aux céréales.", "NO", "NO", "NO", "C"),
        "en": ("Grass-fed, grain finished.", "NO", "NO", "NO", "C"),
        "de": ("Weidefleisch, Getreideendmast.", "NO", "NO", "NO", "C"),
        "nl": ("Grasgevoerd, afgemest met graan.", "NO", "NO", "NO", "C"),
        "es": ("Alimentado con pasto, acabado con cereales.", "NO", "NO", "NO", "C"),
        "it": ("Nutrito a erba, finissaggio con cereali.", "NO", "NO", "NO", "C"),
    },
    "r6": {
        "fr": ("Finition de trois mois avec nos céréales.", "NO", "NO", "NO", "C"),
        "en": ("Three months of finishing on our grain.", "NO", "NO", "NO", "C"),
        "de": ("Drei Monate Endmast mit unserem Getreide.", "NO", "NO", "NO", "C"),
        "nl": ("Drie maanden afmesting met ons graan.", "NO", "NO", "NO", "C"),
        "es": ("Tres meses de engorde con nuestros cereales.", "NO", "NO", "NO", "C"),
        "it": ("Tre mesi di finissaggio con i nostri cereali.", "NO", "NO", "NO", "C"),
    },
    "r7": {
        "fr": ("Un peu d'orge en hiver.", "NO", "NO", "NO", "C"),
        "en": ("A little barley in winter.", "NO", "NO", "NO", "C"),
        "de": ("Im Winter etwas Gerste.", "NO", "NO", "NO", "C"),
        "nl": ("Een beetje gerst in de winter.", "NO", "NO", "NO", "C"),
        "es": ("Un poco de cebada en invierno.", "NO", "NO", "NO", "C"),
        "it": ("Un po' d'orzo in inverno.", "NO", "NO", "NO", "C"),
    },
    "r8": {
        "fr": ("Ensilage de maïs et herbe.", "NO", "NO", "NO", "C"),
        "en": ("Maize silage and grass.", "NO", "NO", "NO", "C"),
        "de": ("Maissilage und Gras.", "NO", "NO", "NO", "C"),
        "nl": ("Snijmaïs en gras.", "NO", "NO", "NO", "C"),
        "es": ("Ensilado de maíz y pasto.", "NO", "NO", "NO", "C"),
        "it": ("Insilato di mais ed erba.", "NO", "NO", "NO", "C"),
    },
    "r10": {
        "fr": ("Herbe, foin et enrubannage d'herbe, jamais de céréales ni de concentrés, de la naissance à l'abattage.", "YES", "YES", "YES", "A"),
        "en": ("Grass, hay and grass silage, never grain or concentrates, from birth to slaughter.", "YES", "YES", "YES", "A"),
        "de": ("Gras, Heu und Grassilage, nie Getreide oder Kraftfutter, von der Geburt bis zur Schlachtung.", "YES", "YES", "YES", "A"),
        "nl": ("Gras, hooi en graskuil, nooit granen of krachtvoer, van geboorte tot slacht.", "YES", "YES", "YES", "A"),
        "es": ("Pasto, heno y ensilado de hierba, nunca cereales ni concentrados, del nacimiento al sacrificio.", "YES", "YES", "YES", "A"),
        "it": ("Erba, fieno e insilato d'erba, mai cereali né concentrati, dalla nascita alla macellazione.", "YES", "YES", "YES", "A"),
    },
    "r11": {
        "fr": ("Foin, herbe et enrubannage d'herbe.", "YES", "UNKNOWN", "UNKNOWN", "B"),
        "en": ("Hay, grass and grass silage.", "YES", "UNKNOWN", "UNKNOWN", "B"),
        "de": ("Heu, Gras und Grassilage.", "YES", "UNKNOWN", "UNKNOWN", "B"),
        "nl": ("Hooi, gras en graskuil.", "YES", "UNKNOWN", "UNKNOWN", "B"),
        "es": ("Heno, pasto y ensilado de hierba.", "YES", "UNKNOWN", "UNKNOWN", "B"),
        "it": ("Fieno, erba e insilato d'erba.", "YES", "UNKNOWN", "UNKNOWN", "B"),
    },
    "r12": {
        "fr": ("Herbe, foin et ensilage.", "UNKNOWN", "UNKNOWN", "UNKNOWN", "B"),
        "en": ("Grass, hay and silage.", "UNKNOWN", "UNKNOWN", "UNKNOWN", "B"),
        "de": ("Gras, Heu und Silage.", "UNKNOWN", "UNKNOWN", "UNKNOWN", "B"),
        "nl": ("Gras, hooi en kuil.", "UNKNOWN", "UNKNOWN", "UNKNOWN", "B"),
        "es": ("Pasto, heno y ensilado.", "UNKNOWN", "UNKNOWN", "UNKNOWN", "B"),
        "it": ("Erba, fieno e insilato.", "UNKNOWN", "UNKNOWN", "UNKNOWN", "B"),
    },
    "r13": {
        "fr": ("Herbe et foin uniquement, pierre à sel, aucune céréale ni concentré, finition comprise.", "YES", "YES", "YES", "A"),
        "en": ("Grass and hay only, salt lick, no grain or concentrates, finishing included.", "YES", "YES", "YES", "A"),
        "de": ("Nur Gras und Heu, Salzstein, kein Getreide und kein Kraftfutter, Endmast eingeschlossen.", "YES", "YES", "YES", "A"),
        "nl": ("Alleen gras en hooi, zoutblok, geen granen of krachtvoer, inclusief afmesting.", "YES", "YES", "YES", "A"),
        "es": ("Solo pasto y heno, bloque de sal, sin cereales ni concentrados, engorde incluido.", "YES", "YES", "YES", "A"),
        "it": ("Solo erba e fieno, blocco di sale, nessun cereale né concentrato, finissaggio compreso.", "YES", "YES", "YES", "A"),
    },
}

ROW9 = {
    "fr": ("Jamais de céréales, de la naissance à l'abattage.", "Complément de céréales donné chaque jour."),
    "en": ("Never any grain, from birth to slaughter.", "Grain supplement given every day."),
    "de": ("Nie Getreide, von der Geburt bis zur Schlachtung.", "Getreideergänzung wird täglich gegeben."),
    "nl": ("Nooit granen, van geboorte tot slacht.", "Graantoevoeding wordt dagelijks gegeven."),
    "es": ("Nunca cereales, del nacimiento al sacrificio.", "Suplemento de cereales dado cada día."),
    "it": ("Mai cereali, dalla nascita alla macellazione.", "Integratore di cereali somministrato ogni giorno."),
}

LABEL_TEXT = {
    "fr": "Membre du label Prairies Strictes (certificat affiché).",
    "en": "Member of the Strict Prairies label (certificate displayed).",
    "de": "Mitglied des Labels Strenge Wiesen (Zertifikat ausgehängt).",
    "nl": "Lid van het label Strenge Weiden (certificaat weergegeven).",
    "es": "Miembro de la etiqueta Praderas Estrictas (certificado expuesto).",
    "it": "Membro dell'etichetta Prati Severi (certificato esposto).",
}


def _case_ids():
    return [f"{row}-{lang}" for row, langs in ROWS.items() for lang in langs] + \
           [f"r9-{lang}" for lang in ROW9] + \
           [f"r14-{lang}" for lang in LABEL_TEXT] + \
           [f"r15-{lang}" for lang in LABEL_TEXT]


@pytest.mark.parametrize("case_id", _case_ids())
def test_tableau_3_4(case_id):
    row, lang = case_id.split("-")
    if row == "r9":
        text1, text2 = ROW9[lang]
        output = AiOutput.model_validate({
            "is_eu_livestock_farm": True, "farm_name": "Ferme Fictive Exemple",
            "source_language": lang,
            "species": [make_species("YES", "YES", "YES")],
            "disqualifying_items": [{"item": "CEREALES", "species_code": "BOVIN",
                                     "quote": text2, "url": FAKE_URL2}],
            "quotes": [{"supports": ["F1", "F2", "F3"], "species_code": "BOVIN",
                        "quote": text1, "url": FAKE_URL}],
            "open_points": [], "contradiction": False, "proposed_case": "A",
        })
        cleaned = clean_output(output, {FAKE_URL: text1, FAKE_URL2: text2})
        assert decide(cleaned).case == "REVIEW"
        return
    if row in ("r14", "r15"):
        text = LABEL_TEXT[lang]
        output = make_output(text, ("UNKNOWN", "UNKNOWN", "UNKNOWN"))
        # citation présente mais faits UNKNOWN : le label seul tranche
        output = output.model_copy(update={
            "quotes": [{"supports": ["F1"], "species_code": "BOVIN",
                        "quote": text, "url": FAKE_URL}]})
        cleaned = clean_output(output, text)
        if row == "r14":
            label = LabelInfo("STRICTLY_FORBIDDEN", membership_proved=True,
                              approved_by_admin=True)
            assert decide(cleaned, label=label).case == "A"
        else:
            label = LabelInfo("TOLERATED_OR_ALLOWED", membership_proved=True,
                              approved_by_admin=False)
            assert decide(cleaned, label=label).case == "B"
        return
    text, f1, f2, f3, expected = ROWS[row][lang]
    output = make_output(text, (f1, f2, f3), disqualifying=(expected == "C"))
    if expected == "C":
        # les faits NO sont soutenus par la citation éliminatoire elle-même
        has_q = any(q.quote == text for q in output.quotes)
        if not has_q:
            output = output.model_copy(update={"quotes": [
                {"supports": ["F1", "F2", "F3"], "species_code": "BOVIN",
                 "quote": text, "url": FAKE_URL}]})
    cleaned = clean_output(output, text)
    result = decide(cleaned)
    assert result.case == expected, f"{row}/{lang}: {text!r}"


def test_label_strict_non_approuve_ne_donne_pas_a():
    text = LABEL_TEXT["fr"]
    output = make_output(text, ("UNKNOWN", "UNKNOWN", "UNKNOWN"))
    output = output.model_copy(update={"quotes": [
        {"supports": ["F1"], "species_code": "BOVIN", "quote": text, "url": FAKE_URL}]})
    cleaned = clean_output(output, text)
    label = LabelInfo("STRICTLY_FORBIDDEN", membership_proved=True, approved_by_admin=False)
    assert decide(cleaned, label=label).case != "A"


def test_vitamines_ou_affaiblissement_ne_donnent_pas_a():
    text = ("Herbe et foin uniquement, vitamine ajoutée, aucune céréale, "
            "finition comprise.")
    cleaned = clean_output(make_output(text), text)
    assert decide(cleaned).case == "REVIEW"
    text2 = "Principalement herbe et foin, sans céréales, finition comprise."
    cleaned2 = clean_output(make_output(text2), text2)
    assert decide(cleaned2).case != "A"


def test_ferme_mixte_en_revue():
    text = "Herbe et foin uniquement, aucune céréale, finition comprise."
    output = make_output(text, open_points=["FERME_MIXTE"])
    cleaned = clean_output(output, text)
    assert decide(cleaned).case == "REVIEW"


def test_pas_une_ferme_ue_ecartee():
    text = "Herbe et foin uniquement."
    output = make_output(text, is_farm=False)
    assert decide(clean_output(output, text)).case == "DISCARD"
