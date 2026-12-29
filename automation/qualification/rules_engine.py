"""Moteur de règles : seul programme à fixer un statut (R5, algorithme 02 §2.1).

Ordre strict, arrêt à la première règle vraie :
 1 IA/quota/erreur -> PAUSE          6 complément / ferme mixte -> REVIEW
 2 citation absente -> réponse jetée 7 F1=F2=F3=YES -> A
 3 pas une ferme UE -> écartée        8 herbe/foin/pâturage -> B
 4 éliminatoire + contraire -> REVIEW 9 rien -> CANDIDATE
 5 éliminatoire -> C
proposed_case de l'IA est toujours ignoré (il est seulement indicatif).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from automation.qualification.models import AiOutput, QualificationCase, SpeciesAssessment

# --- vocabulaire (02 §4) ---------------------------------------------------
GRASS_TERMS = [
    "herbe", "foin", "pâturage", "prairie", "grass", "hay", "pasture", "gras", "heu",
    "weide", " wei ", "hooi", "pasto", "heno", "erba", "fieno", "pascolo",
]
INSUFFICIENT_TERMS = [
    "nourri à l'herbe", "élevé à l'herbe", "plein air", "viande bio", "biologique",
    "grass-fed", "pasture-raised", "free-range", "organic", "weidehaltung",
    "weidefleisch", "freiland", "grasgevoerd", "weidegang", "biologisch",
    "alimentado con pasto", "criado en pastos", "ecológico", "allevato al pascolo",
    "nutrito a erba", "biologico",
]
# Affaiblissements : jamais le cas A (02 §4.4).
ATTENUATORS = [
    "principalement", "essentiellement", "surtout", "autant que possible",
    "le plus souvent", "presque", "en été", "pendant la saison", "mainly", "mostly",
    "hauptsächlich", "überwiegend", "voornamelijk", "principalmente", "prevalentemente",
]
VITAMIN_TERMS = ["vitamine", "vitamins", "vitamin", "vitaminen", "vitaminas"]
SALT_TERMS = ["sel", "pierre à sel", "salt", "minéraux", "minerals", "mineral",
              "salz", "mineralien", "zout", "mineralen", "sal ", "minerales", "sale", "minerali"]
SILAGE_TERMS = ["ensilage", "enrubannage", "silage", "ensilado", "insilato", "kuil", "silage"]
GRASS_SILAGE_TERMS = ["ensilage d'herbe", "enrubannage d'herbe", "grass silage",
                      "gras ensilage", "ensilado de hierba", "ensilado de pasto",
                      "insilato d'erba", "insilato di erba", "grassilage", "graskuil"]
CORN_SILAGE_TERMS = ["ensilage de maïs", "maize silage", "corn silage", "maissilage",
                     "snijmaïs", "ensilado de maíz", "insilato di mais", "maïssilage"]


def _contains(text: str, terms: list[str]) -> bool:
    low = text.lower()
    return any(t in low for t in terms)


def has_attenuator(text: str) -> bool:
    return _contains(text, ATTENUATORS)


def has_vitamins(text: str) -> bool:
    return _contains(text, VITAMIN_TERMS)


def has_bare_silage(text: str) -> bool:
    """« Ensilage » sans plante nommée : F1 ne peut pas valoir YES (02 §2.2-8)."""
    low = text.lower()
    if any(t in low for t in CORN_SILAGE_TERMS):
        return False  # traité comme éliminatoire, pas comme ambigu
    if any(t in low for t in GRASS_SILAGE_TERMS):
        return False
    return any(t in low for t in SILAGE_TERMS)


def mentions_grass(text: str) -> bool:
    return _contains(text, GRASS_TERMS + INSUFFICIENT_TERMS)


@dataclass
class LabelInfo:
    grain_policy: str = "UNKNOWN"  # STRICTLY_FORBIDDEN | TOLERATED_OR_ALLOWED | UNKNOWN
    membership_proved: bool = False
    approved_by_admin: bool = False


@dataclass
class SpeciesDecision:
    species_code: str
    case: QualificationCase
    facts: tuple[str, str, str]


@dataclass
class QualificationResult:
    case: str  # A | B | C | REVIEW | PAUSE | DISCARD
    species_decisions: list[SpeciesDecision] = field(default_factory=list)
    reason: str = ""
    priority_score: int = 0

    @property
    def target_status(self) -> str | None:
        return {"A": "PUBLISHED", "B": "PENDING_EMAIL", "C": "REJECTED",
                "REVIEW": "CANDIDATE", "PAUSE": None, "DISCARD": None}[self.case]


def _get(obj, field: str):
    return obj.get(field) if isinstance(obj, dict) else getattr(obj, field)


def _species_quotes(output: AiOutput, species_code: str) -> list[str]:
    return [_get(q, "quote") for q in output.quotes
            if _get(q, "species_code") in (None, species_code)]


def priority_score(output: AiOutput, *, own_site: bool = False,
                   has_public_email: bool = False) -> int:
    """Score de tri (04 §7.3). Ne décide jamais d'un statut (R5)."""
    score = 0
    text = " ".join(_get(q, "quote") for q in output.quotes)
    if any(sp.no_grain_no_concentrate == "YES" for sp in output.species):
        score += 40
    if any(sp.covers_whole_life_and_finishing == "YES" for sp in output.species):
        score += 25
    if any(sp.diet_grass_hay_only == "YES" for sp in output.species) or mentions_grass(text):
        score += 15
    if own_site:
        score += 10
    if has_public_email:
        score += 10
    return min(100, score)


def _decide_species(
    sp: SpeciesAssessment,
    output: AiOutput,
    label: LabelInfo | None,
) -> SpeciesDecision:
    text = " ".join(_species_quotes(output, sp.species_code))
    facts = [sp.diet_grass_hay_only, sp.no_grain_no_concentrate,
             sp.covers_whole_life_and_finishing]

    # Label strict approuvé + appartenance prouvée : seul, il peut donner A (R7).
    label_strict_approved = bool(
        label and label.grain_policy == "STRICTLY_FORBIDDEN"
        and label.membership_proved and label.approved_by_admin
    )
    if label_strict_approved:
        facts = ["YES", "YES", "YES"]

    eliminatory = any(
        _get(d, "species_code") in (None, sp.species_code)
        for d in output.disqualifying_items
    )
    affirmative = any(f == "YES" for f in facts) or label_strict_approved

    # Règle 4 (par espèce) : éliminatoire ET affirmation contraire -> REVIEW
    if eliminatory and affirmative:
        return SpeciesDecision(sp.species_code, "REVIEW", tuple(facts))
    # Règle 5 : éliminatoire attesté pour l'espèce -> C
    if eliminatory:
        return SpeciesDecision(sp.species_code, "C", tuple(facts))
    # Compléments à préciser repérés dans les citations vérifiées :
    if has_vitamins(text):
        # sel/minéraux admis, vitamines -> revue humaine (D12, 02 §2.2-9)
        return SpeciesDecision(sp.species_code, "REVIEW", tuple(facts))
    if has_attenuator(text):
        # affaiblissement : jamais A ; herbe mentionnée -> B
        return SpeciesDecision(sp.species_code,
                               "B" if mentions_grass(text) else "REVIEW", tuple(facts))
    if has_bare_silage(text) and facts[0] == "YES":
        facts[0] = "UNKNOWN"  # ensilage sans plante nommée (02 §2.2-8)
    # Règle 7 : F1 = F2 = F3 = YES -> A
    if facts == ["YES", "YES", "YES"]:
        return SpeciesDecision(sp.species_code, "A", tuple(facts))
    # Règle 8 : herbe / foin / pâturage mentionné -> B
    label_member = bool(label and label.membership_proved)
    if any(f == "YES" for f in facts) or mentions_grass(text) or label_member:
        return SpeciesDecision(sp.species_code, "B", tuple(facts))
    return SpeciesDecision(sp.species_code, "REVIEW", tuple(facts))


def decide(
    output: AiOutput,
    *,
    ai_available: bool = True,
    citations_valid: bool = True,
    label: LabelInfo | None = None,
    own_site: bool = False,
    has_public_email: bool = False,
) -> QualificationResult:
    """Applique l'algorithme 02 §2.1 dans l'ordre. `output` supposé nettoyé
    par evidence_validator.clean_output (faits sans citation ramenés à UNKNOWN)."""
    score = priority_score(output, own_site=own_site, has_public_email=has_public_email)

    # 1. IA indisponible / quota / erreur de lecture -> PAUSE, aucun changement (R10)
    if not ai_available:
        return QualificationResult("PAUSE", reason="AI_UNAVAILABLE", priority_score=score)
    # 2. Citation absente du texte lu -> réponse de l'IA jetée (R6)
    if not citations_valid:
        return QualificationResult("DISCARD", reason="CITATION_NOT_VERBATIM",
                                   priority_score=score)
    # 3. La page ne concerne pas une ferme d'élevage de l'UE -> écartée
    if not output.is_eu_livestock_farm:
        return QualificationResult("DISCARD", reason="NOT_EU_LIVESTOCK_FARM",
                                   priority_score=score)

    species = output.species or []
    decisions = [_decide_species(sp, output, label) for sp in species]
    cases = [d.case for d in decisions]

    # 4. Contradiction globale ou (éliminatoire + contraire) -> REVIEW
    if output.contradiction or "REVIEW" in cases and any(
        d.species_code and any(_get(i, "species_code") in (None, d.species_code)
                               for i in output.disqualifying_items)
        for d in decisions if d.case == "REVIEW"
    ):
        return QualificationResult("REVIEW", decisions, "CONTRADICTION", score)
    if "REVIEW" in cases and ("COMPLEMENT_A_PRECISER" in output.open_points
                               or has_vitamins(" ".join(
                                   _get(q, "quote") for q in output.quotes))):
        return QualificationResult("REVIEW", decisions, "COMPLEMENT_A_PRECISER", score)

    # 6. Ferme mixte (avant l'aggrégation A/B/C) -> REVIEW : l'humain tranche
    if "FERME_MIXTE" in output.open_points:
        return QualificationResult("REVIEW", decisions, "FERME_MIXTE", score)
    if cases and "A" in cases and "C" in cases:
        # espèces jugées séparément, fiche limitée aux espèces prouvées : revue
        return QualificationResult("REVIEW", decisions, "FERME_MIXTE", score)

    # 5. Éliminatoire pour l'espèce concernée (toutes les espèces jugées C) -> C
    if cases and all(c == "C" for c in cases):
        return QualificationResult("C", decisions, "DISQUALIFYING_ITEM", score)
    # 7. Toutes les espèces prouvées YES/YES/YES -> A
    if cases and all(c == "A" for c in cases):
        return QualificationResult("A", decisions, "PROVEN", score)
    # 8. Herbe mentionnée sans élément éliminatoire -> B
    if "B" in cases:
        return QualificationResult("B", decisions, "GRASS_MENTIONED", score)
    if "C" in cases:
        return QualificationResult("REVIEW", decisions, "FERME_MIXTE", score)
    if "REVIEW" in cases:
        return QualificationResult("REVIEW", decisions, "AMBIGUOUS", score)
    # 9. Rien d'exploitable -> reste CANDIDATE, non publié
    return QualificationResult("REVIEW", decisions, "NOTHING_USABLE", score)


def can_auto_publish(result: QualificationResult, *, double_reading_agrees: bool,
                     human_validated: bool = False) -> bool:
    """A ne publie seul que si accord humain ou double lecture concordante (R16, P7)."""
    return result.case == "A" and (human_validated or double_reading_agrees)
