"""04 §17 points 1, 4, 5, 6, 7, 9 + e-mails (modèles, STOP, magic link)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from automation.core.checkpoint import CheckpointStore
from automation.core.lock import GlobalLock, InMemoryAdvisoryLock
from automation.core.quota_manager import QuotaManager
from automation.core.settings import Settings
from automation.discovery.deduplicator import Candidate, Deduplicator, normalize_name
from automation.email.email_sender import (
    AmbiguousSend, EmailSender, load_template, render_template,
)
from automation.email.magic_link import MagicLinkStore, create_magic_link, is_usable, token_hash
from automation.email.reply_processor import (
    ParsedReply, classify_reply_text, process_replies, strip_quoted_and_signature,
)
from tests.conftest import FAKE_EMAIL

NOW = datetime(2027, 6, 1, 12, 0, tzinfo=timezone.utc)
CENTRAL = {
    "fr": "Vos animaux sont-ils engraissés aux céréales avant leur abattage ?",
    "en": "Are your animals fattened on grain before slaughter?",
    "de": "Werden Ihre Tiere vor der Schlachtung mit Getreide gemästet?",
    "nl": "Worden uw dieren vóór de slacht met granen afgemest?",
    "es": "¿Se engorda a sus animales con cereales antes del sacrificio?",
    "it": "I vostri animali vengono ingrassati con cereali prima della macellazione?",
}


def test_question_centrale_exacte_6_langues():
    for lang, question in CENTRAL.items():
        assert question in load_template(lang), lang
    subject, body = render_template("fr", producer_id=12, farm_name="Ferme Fictive",
                                    source_url="https://exemple.invalid",
                                    privacy_url="https://exemple.invalid/privacy",
                                    responsible_name="Responsable")
    assert "[Ref: #EGP-12]" in subject
    assert "STOP" in body


# 04 §17-1 : reprise sans doublon.
def test_reprise_sans_doublon():
    store = CheckpointStore()
    candidates = [Candidate(name="Ferme Fictive", url="https://exemple.invalid/a"),
                  Candidate(name="Autre Ferme Fictive", url="https://exemple.invalid/b")]
    processed = []
    # premier passage interrompu après le 1er candidat
    for i, cand in enumerate(candidates):
        if store.is_done(cand.url):
            continue
        processed.append(cand.url)
        store.mark_done(cand.url)
        if i == 0:
            break
    # relance : seul le second candidat est traité, aucun doublon
    for cand in candidates:
        if not store.is_done(cand.url):
            processed.append(cand.url)
            store.mark_done(cand.url)
    assert processed == ["https://exemple.invalid/a", "https://exemple.invalid/b"]
    assert normalize_name("Ferme Fictive !") == "ferme fictive"


def test_deduplicateur_ordre():
    dedup = Deduplicator()
    cand = Candidate(name="Ferme Fictive", url="https://exemple.invalid/x",
                     email=FAKE_EMAIL, commune="Exempletown", country_code="FR")
    assert dedup.filter_new([cand, cand]) == [cand]


# 04 §17-4 : coupure entre RESERVED et SENT -> aucun second e-mail.
class _CrashySmtp:
    def __init__(self):
        self.sent = 0

    def send_message(self, msg):
        self.sent += 1
        raise AmbiguousSend("coupure après RESERVED, avant SENT")


class _RecordingDb:
    def __init__(self):
        self.events = []
        self.reserved = False

    def fetchone(self, sql, params=()):
        if "returning id" in sql:
            self.events.append("INSERT_RESERVED")
            self.reserved = True
            return {"id": 99}
        if "contact_history" in sql:  # _existing_reservation
            return {"?column?": 1} if self.reserved else None
        return None

    def execute(self, sql, params=()):
        self.events.append(f"UPDATE:{params[0]}" if params else "UPDATE")
        return 1

    def fetchall(self, sql, params=()):
        return []


def test_coupure_reserved_sent_aucun_second_email():
    db = _RecordingDb()
    smtp = _CrashySmtp()
    sender = EmailSender(Settings(), QuotaManager(), db=db,
                         smtp_factory=lambda: smtp)
    kwargs = dict(producer_id=5, email=FAKE_EMAIL, language="fr",
                  farm_name="Ferme Fictive", source_url="https://exemple.invalid",
                  privacy_url="https://exemple.invalid/privacy",
                  responsible_name="Responsable")
    first = sender.send_verification(**kwargs)
    assert first == "RESERVED"
    assert smtp.sent == 1
    assert db.events[0] == "INSERT_RESERVED"  # RESERVED avant tout SMTP
    second = sender.send_verification(**kwargs)
    assert second == "SKIPPED_RESERVED"
    assert smtp.sent == 1  # jamais de second e-mail


def test_envoi_normal_passe_sent():
    db = _RecordingDb()
    sent = []

    class OkSmtp:
        def send_message(self, msg):
            sent.append(msg)
            return {}

    sender = EmailSender(Settings(), QuotaManager(), db=db,
                         smtp_factory=lambda: OkSmtp())
    status = sender.send_verification(
        producer_id=5, email=FAKE_EMAIL, language="fr", farm_name="Ferme Fictive",
        source_url="https://exemple.invalid",
        privacy_url="https://exemple.invalid/privacy", responsible_name="R")
    assert status == "SENT"
    assert len(sent) == 1
    assert "UPDATE:SENT" in db.events


def test_plafonds_quotidiens_emails():
    from automation.core.quota_manager import PausedQuota
    import pytest
    sender = EmailSender(Settings(), QuotaManager(), db=_RecordingDb(),
                         smtp_factory=lambda: object())
    with pytest.raises(PausedQuota):
        sender.send_verification(
            producer_id=5, email=FAKE_EMAIL, language="fr", farm_name="F",
            source_url="https://exemple.invalid", privacy_url="https://p.invalid",
            responsible_name="R", sent_today_verification=8, sent_today_total=8)


# 04 §17-5 : réponse citant le message d'origine.
def test_reponse_citant_origine():
    body = (
        "Bonjour, merci pour votre message.\n"
        "Non, mes animaux ne reçoivent jamais de céréales ni de soja, "
        "de la naissance à l'abattage.\n"
        "Le mardi 1 juin 2027, EU Grass Producers a écrit :\n"
        "> 1. Vos animaux sont-ils engraissés aux céréales avant leur abattage ?\n"
        "> 2. Reçoivent-ils du soja ou des concentrés ?\n"
        "> Pouvez-vous répondre STOP si...\n"
        "Cordialement,\nJean Fictif\nFerme Fictive\n"
    )
    cleaned = strip_quoted_and_signature(body)
    assert "sont-ils engraissés" not in cleaned
    assert "STOP" not in cleaned
    assert classify_reply_text(cleaned) == "CONFIRMED_100_GRASS"


def test_rattachement_ref_et_expdt_different():
    replies = [ParsedReply(message_id="m1", sender="Autre Personne <a@b.invalid>",
                           subject="Re: Question [Ref: #EGP-42]",
                           body="Non, jamais de céréales, de la naissance à l'abattage.",
                           cleaned="Non, jamais de céréales, de la naissance à l'abattage.")]
    actions = process_replies(replies, known_senders={42: FAKE_EMAIL})
    assert actions[0].producer_id == 42
    assert actions[0].needs_human is True  # expéditeur différent -> revue


def test_stop_vers_suppression():
    assert classify_reply_text("STOP") == "STOP"
    assert classify_reply_text("Merci de ne plus écrire, STOP") == "STOP"


def test_message_unique_reply_message_id():
    replies = [ParsedReply(message_id="m1", sender=FAKE_EMAIL,
                           subject="[Ref: #EGP-3]", body="Oui",
                           cleaned="Oui")]
    seen = {"m1"}
    actions = process_replies(replies, seen_message_ids=seen)
    assert actions[0].verdict == "DUPLICATE"


# 04 §17-6 : magic link réutilisé ou expiré refusé.
def test_magic_link_usage_unique_et_expiration():
    store = MagicLinkStore(pepper="poivre-fictif")
    token, record = store.request(9, NOW)
    assert token not in (record.token_hash or "")
    assert record.token_hash == token_hash(token, "poivre-fictif")
    assert store.redeem(token, NOW) is not None
    assert store.redeem(token, NOW) is None  # seconde utilisation refusée
    token2, record2 = create_magic_link(9, NOW, "poivre-fictif")
    assert is_usable(record2, NOW + timedelta(hours=25)) is False
    assert is_usable(record2, NOW + timedelta(hours=23)) is True


def test_magic_link_2_par_jour():
    store = MagicLinkStore()
    assert store.request(4, NOW) is not None
    assert store.request(4, NOW) is not None
    assert store.request(4, NOW) is None


# 04 §17-7 : deux robots lancés ensemble, un seul écrit.
def test_deux_robots_un_seul_ecrit():
    backend = InMemoryAdvisoryLock()
    sleeps = []
    lock_a = GlobalLock(lambda: backend.try_acquire("A"),
                        lambda: backend.release("A"), attempts=1)
    lock_b = GlobalLock(lambda: backend.try_acquire("B"),
                        lambda: backend.release("B"), attempts=3,
                        delay_seconds=300, sleep_fn=sleeps.append)
    assert lock_a.acquire() is True
    assert lock_b.acquire() is False
    assert sleeps == [300, 300]
    lock_a.release()
    assert lock_b.acquire() is True


# 04 §17-9 : dry-run pilote sans publication ni e-mail.
def test_dry_run_sans_publication_sans_email():
    sent = []

    class OkSmtp:
        def send_message(self, msg):
            sent.append(msg)

    sender = EmailSender(Settings(), QuotaManager(), db=_RecordingDb(),
                         smtp_factory=lambda: OkSmtp())
    status = sender.send_verification(
        producer_id=5, email=FAKE_EMAIL, language="fr", farm_name="F",
        source_url="https://exemple.invalid", privacy_url="https://p.invalid",
        responsible_name="R", dry_run=True)
    assert status == "DRY_RUN"
    assert sent == []
    actions = process_replies(
        [ParsedReply(message_id="x", cleaned="Oui")], dry_run=True)
    assert actions[0].verdict == "UNMATCHED"  # aucun rattachement possible
    assert actions[0].producer_id is None
