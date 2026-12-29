"""Envoi des e-mails de vérification (04 §8.2) — robot EMAILS.

Règles : RESERVED inséré AVANT le SMTP (la base applique R8 et les oppositions) ;
coupure entre RESERVED et SENT = aucun renvoi ; 10 envois/jour tous messages,
8 vérifications au plus ; jamais de relance ; modèle fixe relu par langue.

CLI : python -m automation.email.email_sender [--dry-run]
"""
from __future__ import annotations

import argparse
import logging
import smtplib
import ssl
import sys
import uuid
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path

from automation.core.database import hash_value
from automation.core.quota_manager import PausedQuota, QuotaManager, quota_manager_for_db
from automation.core.settings import Settings

log = logging.getLogger("emails")
TEMPLATES_DIR = Path(__file__).parent / "templates"
SUPPORTED_LANGUAGES = ("fr", "en", "de", "nl", "es", "it")
MAX_EMAILS_PER_DAY = 10
MAX_VERIFICATION_EMAILS_PER_DAY = 8
CONTACT_RULE_YEARS = 5


class CertainFailure(Exception):
    """Erreur certaine avant acceptation SMTP : la ligne peut passer FAILED."""


class AmbiguousSend(Exception):
    """Doute sur l'envoi : rester RESERVED, qui bloque tout renvoi 5 ans (04 §8.2-3)."""


def add_years(moment: datetime, years: int) -> datetime:
    try:
        return moment.replace(year=moment.year + years)
    except ValueError:  # 29 février
        return moment.replace(year=moment.year + years, month=2, day=28)


def contact_allowed(sent_ats: list[datetime], now: datetime, *, kind: str = "VERIFICATION",
                    suppressed: bool = False) -> bool:
    """Miroir du trigger enforce_contact_rules : 1 contact / 5 ans / ferme+adresse.

    kind != VERIFICATION (ex. MAGIC_LINK demandé par l'éleveur) : hors règle 5 ans.
    """
    if suppressed:
        return False
    if kind != "VERIFICATION":
        return True
    cutoff = add_years(now, -CONTACT_RULE_YEARS)
    return not any(sent > cutoff for sent in sent_ats)


def load_template(language: str) -> str:
    lang = (language or "fr").lower()[:2]
    if lang not in SUPPORTED_LANGUAGES:
        raise ValueError(f"aucun modèle relu pour la langue {language!r}")
    return (TEMPLATES_DIR / f"{lang}.txt").read_text(encoding="utf-8")


def render_template(language: str, *, producer_id: int, farm_name: str, source_url: str,
                    privacy_url: str, responsible_name: str) -> tuple[str, str]:
    template = load_template(language)
    body = template.format(producer_id=producer_id, farm_name=farm_name,
                           source_url=source_url, privacy_url=privacy_url,
                           responsible_name=responsible_name)
    lines = body.splitlines()
    subject = lines[0].split(":", 1)[1].strip() if lines and ":" in lines[0] else "EU Grass Producers"
    return subject, "\n".join(lines[1:]).strip() + "\n"


def default_smtp_factory(settings: Settings):
    def factory():
        ctx = ssl.create_default_context()
        return smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30), ctx
    return factory


class EmailSender:
    def __init__(self, settings: Settings, quota: QuotaManager, db=None, *,
                 smtp_factory=None, pepper: str | None = None):
        self.settings = settings
        self.quota = quota
        self.db = db
        self._smtp_factory = smtp_factory
        self.pepper = pepper or settings.hash_pepper

    # -- adaptateurs base --------------------------------------------------
    def _db_insert_reserved(self, producer_id: int, email: str, language: str,
                            kind: str) -> int:
        if self.db is None:
            return -1
        row = self.db.fetchone(
            "insert into public.contact_history "
            "(producer_id, kind, email_address, email_hash, language, delivery_status) "
            "values (%s, %s, %s, %s, %s, 'RESERVED') returning id",
            (producer_id, kind, email, hash_value(email, self.pepper), language),
        )
        return int(row["id"]) if row else -1

    def _db_set_status(self, contact_id: int, status: str, message_id: str | None = None) -> None:
        if self.db is None or contact_id < 0:
            return
        self.db.execute(
            "update public.contact_history set delivery_status = %s, message_id = %s "
            "where id = %s",
            (status, message_id, contact_id),
        )

    def _existing_reservation(self, producer_id: int) -> bool:
        """Une ligne non FAILED récente bloque tout nouvel envoi (miroir SQL)."""
        if self.db is None:
            return False
        row = self.db.fetchone(
            "select 1 from public.contact_history where producer_id = %s "
            "and kind = 'VERIFICATION' and delivery_status <> 'FAILED' "
            "and sent_at > now() - interval '5 years' limit 1",
            (producer_id,),
        )
        return row is not None

    # -- envoi -------------------------------------------------------------
    def _smtp_send(self, sender: str, recipient: str, subject: str, body: str) -> str:
        message_id = f"<egp-{uuid.uuid4().hex}@eu-grass-producers.invalid>"
        msg = EmailMessage()
        msg["From"] = sender
        msg["To"] = recipient
        msg["Subject"] = subject
        msg["Message-ID"] = message_id
        msg.set_content(body)
        if self._smtp_factory is None:
            factory = default_smtp_factory(self.settings)
            server, ctx = factory()
            with server:
                server.starttls(context=ctx)
                server.login(self.settings.smtp_user or "", self.settings.smtp_password or "")
                server.send_message(msg)
        else:
            server = self._smtp_factory()
            send = getattr(server, "send_message", None) or getattr(server, "sendmail")
            send(msg)
            close = getattr(server, "close", None)
            if close:
                close()
        return message_id

    def send_verification(self, *, producer_id: int, email: str, language: str,
                          farm_name: str, source_url: str, privacy_url: str,
                          responsible_name: str, kind: str = "VERIFICATION",
                          sent_today_verification: int = 0,
                          sent_today_total: int = 0,
                          dry_run: bool = False) -> str:
        """Renvoie le statut final : SENT | FAILED | RESERVED | SKIPPED | DRY_RUN…"""
        if dry_run:
            log.info("dry-run e-mail id=%s kind=%s", producer_id, kind)
            return "DRY_RUN"
        # Plafonds journaliers (04 §8.2) : 10 tous messages, 8 vérifications.
        if sent_today_total >= MAX_EMAILS_PER_DAY:
            raise PausedQuota("MAILBOX", "EMAILS")
        if kind == "VERIFICATION" and sent_today_verification >= MAX_VERIFICATION_EMAILS_PER_DAY:
            raise PausedQuota("MAILBOX", "EMAILS")
        if not self.quota.reserve("MAILBOX", "EMAILS", 1):
            raise PausedQuota("MAILBOX", "EMAILS")
        # 1) RESERVED d'abord : la base refuse opposition et doublon < 5 ans (R8).
        if kind == "VERIFICATION" and self._existing_reservation(producer_id):
            return "SKIPPED_RESERVED"
        try:
            contact_id = self._db_insert_reserved(producer_id, email, language, kind)
        except Exception as exc:
            if "EGP_CONTACT" in str(exc):
                return "SKIPPED_CONTACT_RULE"
            raise
        subject, body = render_template(
            language, producer_id=producer_id, farm_name=farm_name,
            source_url=source_url, privacy_url=privacy_url,
            responsible_name=responsible_name)
        sender = self.settings.smtp_user or "contact@eu-grass-producers.invalid"
        try:
            message_id = self._smtp_send(sender, email, subject, body)
        except CertainFailure:
            self._db_set_status(contact_id, "FAILED")
            return "FAILED"
        except AmbiguousSend:
            # Doute : on reste RESERVED -> aucun second e-mail ne partira.
            log.info("envoi incertain id=%s : RESERVED conservé, aucun renvoi", producer_id)
            return "RESERVED"
        except Exception:
            # Erreur SMTP avant acceptation prouvée : FAILED seulement si certaine.
            # Par prudence (04 §8.2-3), tout doute laisse RESERVED.
            log.info("envoi interrompu id=%s : RESERVED conservé, aucun renvoi", producer_id)
            return "RESERVED"
        self._db_set_status(contact_id, "SENT", message_id)
        return "SENT"

    def send_magic_link(self, *, producer_id: int, email: str, language: str,
                        farm_name: str, link: str, dry_run: bool = False) -> str:
        """Envoie le lien unique (24 h, usage unique) ; hors règle des 5 ans."""
        if dry_run:
            log.info("dry-run lien unique id=%s", producer_id)
            return "DRY_RUN"
        if not self.quota.reserve("MAILBOX", "EMAILS", 1):
            raise PausedQuota("MAILBOX", "EMAILS")
        contact_id = self._db_insert_reserved(producer_id, email, language, "MAGIC_LINK")
        subject, body = render_magic_link(language, link, farm_name)
        sender = self.settings.smtp_user or "contact@eu-grass-producers.invalid"
        try:
            message_id = self._smtp_send(sender, email, subject, body)
        except CertainFailure:
            self._db_set_status(contact_id, "FAILED")
            return "FAILED"
        except Exception:
            # Doute sur l'envoi : RESERVED conservé, aucun second message.
            log.info("envoi lien unique incertain id=%s", producer_id)
            return "RESERVED"
        self._db_set_status(contact_id, "SENT", message_id)
        return "SENT"


CANDIDATES_SQL = """
select p.id, p.public_email, p.source_language, p.farm_name, p.website_url,
       p.email_source_url
from public.producers p
where p.status = 'PENDING_EMAIL' and p.public_email is not null
  and p.email_source_url is not null and not p.review_required
  and not exists (select 1 from public.contact_history c
    where c.producer_id = p.id and c.kind = 'VERIFICATION'
      and c.delivery_status <> 'FAILED'
      and c.sent_at > now() - interval '5 years')
order by p.priority_score desc, p.created_at limit %s
"""

MAGIC_LINK_TEXTS: dict[str, tuple[str, str]] = {
    "fr": (
        "Votre lien pour mettre à jour votre fiche EU Grass Producers",
        "Bonjour,\n\nVous avez demandé à mettre à jour la fiche de {farm_name}.\n"
        "Lien unique, valable 24 heures et à usage unique :\n{link}\n\n"
        "Si vous n'êtes pas à l'origine de cette demande, ignorez ce message.\n"
        "EU Grass Producers\n",
    ),
    "en": (
        "Your link to update your EU Grass Producers listing",
        "Hello,\n\nYou asked to update the listing for {farm_name}.\n"
        "Single-use link, valid for 24 hours:\n{link}\n\n"
        "If you did not request this, ignore this message.\n"
        "EU Grass Producers\n",
    ),
    "de": (
        "Ihr Link zur Aktualisierung Ihres EU Grass Producers Eintrags",
        "Guten Tag,\n\nSie möchten den Eintrag {farm_name} aktualisieren.\n"
        "Einmalig verwendbarer Link, 24 Stunden gültig:\n{link}\n\n"
        "Falls Sie dies nicht angefordert haben, ignorieren Sie diese Nachricht.\n"
        "EU Grass Producers\n",
    ),
    "nl": (
        "Uw link om uw EU Grass Producers vermelding bij te werken",
        "Hallo,\n\nU vroeg om de vermelding {farm_name} bij te werken.\n"
        "Eenmalig te gebruiken link, 24 uur geldig:\n{link}\n\n"
        "Heeft u dit niet aangevraagd? Negeer dit bericht.\n"
        "EU Grass Producers\n",
    ),
    "es": (
        "Su enlace para actualizar su ficha de EU Grass Producers",
        "Hola,\n\nHa solicitado actualizar la ficha de {farm_name}.\n"
        "Enlace de un solo uso, válido durante 24 horas:\n{link}\n\n"
        "Si no ha realizado esta solicitud, ignore este mensaje.\n"
        "EU Grass Producers\n",
    ),
    "it": (
        "Il tuo link per aggiornare la scheda EU Grass Producers",
        "Buongiorno,\n\nHai chiesto di aggiornare la scheda di {farm_name}.\n"
        "Link monouso, valido 24 ore:\n{link}\n\n"
        "Se non hai richiesto tu questo messaggio, ignorarlo.\n"
        "EU Grass Producers\n",
    ),
}

PENDING_MAGIC_SQL = """
select ml.id as link_id, ml.producer_id, p.slug, p.public_email, p.source_language,
       p.farm_name,
       (select count(*) from public.magic_links m2
         where m2.producer_id = ml.producer_id
           and m2.requested_at > now() - interval '1 day') as requests_today
from public.magic_links ml
join public.producers p on p.id = ml.producer_id
where ml.token_hash is null and ml.used_at is null
  and ml.requested_at > now() - interval '1 day'
  and p.status in ('PUBLISHED', 'SUSPENDED')
  and p.public_email is not null
order by ml.requested_at asc
limit %s
"""


def render_magic_link(language: str, link: str, farm_name: str) -> tuple[str, str]:
    lang = (language or "fr").lower()[:2]
    subject, body = MAGIC_LINK_TEXTS.get(lang, MAGIC_LINK_TEXTS["fr"])
    return subject, body.format(link=link, farm_name=farm_name or "")


def run_email_pipeline(db, sender: EmailSender, *, dry_run: bool = False,
                       privacy_url: str = "", responsible_name: str = "",
                       limit: int = MAX_VERIFICATION_EMAILS_PER_DAY) -> dict:
    summary = {"sent": 0, "failed": 0, "skipped": 0, "reserved": 0}
    if db is None:
        return summary
    rows = db.fetchall(CANDIDATES_SQL, (limit,))
    for row in rows:
        status = sender.send_verification(
            producer_id=row["id"], email=row["public_email"],
            language=row.get("source_language") or "fr", farm_name=row.get("farm_name") or "",
            source_url=row.get("email_source_url") or row.get("website_url") or "",
            privacy_url=privacy_url, responsible_name=responsible_name,
            dry_run=dry_run)
        summary[{"SENT": "sent", "FAILED": "failed", "RESERVED": "reserved"}.get(status, "skipped")] += 1
        log.info("EMAILS id=%s statut=%s", row["id"], status)
    return summary


def process_pending_magic_links(db, sender: EmailSender, settings: Settings, *,
                                dry_run: bool = False, limit: int = 2) -> dict:
    """Traite les demandes de lien unique déposées par le Worker (04 §8.5).

    Seul le HMAC du jeton est enregistré ; le lien n'est envoyé qu'à l'adresse
    déjà connue de la fiche. 24 h, usage unique, 2 demandes par fiche et par jour.
    """
    from automation.email.magic_link import token_hash as make_token_hash

    summary = {"sent": 0, "failed": 0, "reserved": 0, "skipped": 0}
    if db is None:
        return summary
    rows = db.fetchall(PENDING_MAGIC_SQL, (limit,))
    for row in rows:
        if int(row.get("requests_today") or 0) > 2:
            summary["skipped"] += 1
            continue
        lang = (row.get("source_language") or "fr").lower()[:2]
        if lang not in SUPPORTED_LANGUAGES:
            lang = "en"
        if dry_run:
            log.info("dry-run lien unique id=%s", row["producer_id"])
            summary["skipped"] += 1
            continue
        import secrets

        token = secrets.token_urlsafe(32)
        updated = db.fetchone(
            "update public.magic_links set token_hash = %s, "
            "expires_at = now() + interval '24 hours', requested_at = now() "
            "where id = %s and token_hash is null and used_at is null returning id",
            (make_token_hash(token, settings.hash_pepper), row["link_id"]),
        )
        if updated is None:
            summary["skipped"] += 1
            continue
        link = (f"{settings.site_url.rstrip('/')}/{lang}/farmer/update/"
                f"#token={token}&slug={row['slug']}")
        status = sender.send_magic_link(
            producer_id=row["producer_id"], email=row["public_email"],
            language=lang, farm_name=row.get("farm_name") or "", link=link)
        if status == "SENT":
            summary["sent"] += 1
        elif status == "FAILED":
            summary["failed"] += 1
            # Échec certain avant acceptation : le jeton est annulé, la demande reste comptée.
            db.execute("update public.magic_links set token_hash = null, expires_at = null "
                       "where id = %s", (row["link_id"],))
        else:
            summary["reserved"] += 1
        log.info("lien unique id=%s statut=%s", row["producer_id"], status)
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="EMAILS")
    parser.add_argument("--dry-run", action="store_true",
                        help="aucun e-mail envoyé, aucune ligne écrite")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    settings = Settings.from_env()
    if args.dry_run and not settings.database_url_robot:
        log.info("EMAILS dry-run : aucune base, aucun e-mail envoyé")
        return 0
    from automation.core.database import connect
    from automation.core.heartbeat import send_heartbeat
    from automation.core.lock import db_lock, robot_lock
    from automation.email.reply_processor import process_inbox_with_settings

    db = connect(settings.database_url_robot)
    try:
        sender = EmailSender(settings, quota_manager_for_db(db), db=db)
        with robot_lock(db_lock(db, "EMAILS")) as got:
            if not got:
                log.info("EMAILS : un autre robot écrit déjà, sortie sans erreur")
                return 0
            try:
                magic = process_pending_magic_links(db, sender, settings, dry_run=args.dry_run)
                summary = run_email_pipeline(
                    db, sender, dry_run=args.dry_run,
                    privacy_url=(settings.site_url.rstrip("/") + "/fr/privacy/"),
                    responsible_name="EU Grass Producers")
            except PausedQuota:
                log.info("EMAILS PAUSED_QUOTA")
                send_heartbeat(settings.heartbeat_url, dry_run=args.dry_run)
                return 0
            replies = process_inbox_with_settings(db, settings, dry_run=args.dry_run)
            log.info("EMAILS terminé : liens=%s envois=%s réponses=%s", magic, summary, replies)
            send_heartbeat(settings.heartbeat_url, dry_run=args.dry_run)
            return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
