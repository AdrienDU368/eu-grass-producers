"""Réception IMAP des réponses (04 §8.4) — robot EMAILS (partie réception).

Chaque message traité une seule fois (reply_message_id unique) ; rattachement par
In-Reply-To / References / [Ref: #EGP-id] ; message cité et signature retirés ;
piège du oui/non : un « Oui » isolé vaut AMBIGUOUS_NEEDS_HUMAN, un « Non » clair
et expliqué vaut CONFIRMED_100_GRASS ; STOP -> suppression_list.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email import policy
from email.parser import BytesParser
from typing import Callable

from automation.core.database import hash_value

log = logging.getLogger("emails")

REF_RE = re.compile(r"#EGP-(\d+)")
STOP_WORDS = {"stop", "arrêt", "arret", "unsubscribe", "désinscription", "desinscripcion",
              "baja", "cancellami", "uitschrijven", "afmelden", "abmelden", "disiscriviti"}

GRAIN_WORDS = [
    "céréale", "cereale", "grain", "getreide", "granen", "krachtvoer", "mais", "maïs",
    "soja", "soia", "soy", "concentré", "concentrate", "kraftfutter", "pienso",
    "mangimi", "concentrés", "orge", "barley", "blé", "wheat", "gerste", "weizen",
]
NEGATION_WORDS = ["non", "aucun", "jamais", "sans", "no ", "never", "without", "kein",
                  "ohne", "nie", "geen", "zonder", "nooit", "sin ", "nunca", "senza",
                  "mai ", "ne ", "not "]
LIFE_WORDS = [
    "toute sa vie", "toute la vie", "naissance", "abattage", "finition comprise",
    "whole life", "birth", "slaughter", "never", "always", "von geburt", "lebenslang",
    "schlachtung", "immer", "altijd", "geboorte", "slacht", "toda su vida",
    "nacimiento", "sacrificio", "sempre", "per tutta la vita", "nascita",
    "macellazione", "toujours", "toujours", "any time", "at any",
]


@dataclass
class ParsedReply:
    message_id: str | None = None
    in_reply_to: str | None = None
    references: list[str] = field(default_factory=list)
    sender: str = ""
    subject: str = ""
    body: str = ""
    cleaned: str = ""


@dataclass
class ReplyAction:
    producer_id: int | None
    verdict: str  # CONFIRMED_100_GRASS | USES_GRAIN_REJECTED | AMBIGUOUS_NEEDS_HUMAN | STOP | UNMATCHED | AUTO_REPLY | DUPLICATE
    needs_human: bool = False
    quote: str = ""


def parse_raw_email(raw: bytes) -> ParsedReply:
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                body = part.get_payload(decode=True).decode("utf-8", errors="replace")
                break
    else:
        payload = msg.get_payload(decode=True)
        body = payload.decode("utf-8", errors="replace") if payload else str(msg.get_payload() or "")
    references = (msg.get("References") or "").split()
    return ParsedReply(
        message_id=_clean_msgid(msg.get("Message-ID")),
        in_reply_to=_clean_msgid(msg.get("In-Reply-To")),
        references=[_clean_msgid(r) for r in references if _clean_msgid(r)],
        sender=str(msg.get("From") or ""), subject=str(msg.get("Subject") or ""),
        body=body, cleaned=strip_quoted_and_signature(body),
    )


def _clean_msgid(value: str | None) -> str | None:
    if not value:
        return None
    value = value.strip().strip("<>")
    return value or None


def strip_quoted_and_signature(body: str) -> str:
    """Retire le message d'origine cité (contient « céréales », « soja »...) et la signature."""
    lines = (body or "").splitlines()
    kept: list[str] = []
    for line in lines:
        stripped = line.strip()
        # ligne de séparation classique des citations
        if re.match(r"^-{2,}\s*$", stripped) and kept and not any(c.isalnum() for c in stripped):
            # sépare souvent la signature ; on arrête aussi la citation si suivie d'entêtes
            if any(k in " ".join(lines[len(kept):]).lower()[:200]
                   for k in ("de :", "from:", "objet :", "subject:")):
                break
        if stripped.startswith(">"):
            continue
        low = stripped.lower()
        if re.search(r"\b(a écrit|wrote|schrieb|escribió|ha scritto|gescreven)\b", low) and ":" in stripped:
            break  # début du message cité
        if low.startswith(("de :", "from:", "objet :", "subject:", "betreff:", "onderwerp:",
                           "asunto:", "oggetto:", "sent:", "envoyé:", "date :")):
            # en-tête du message cité : on saute cette ligne et la suite citée éventuelle
            if kept:
                continue
        if stripped == "--" or stripped == "-- ":
            break  # signature standard
        kept.append(line)
    text = "\n".join(kept)
    # signature usuelle en fin de message : nom/adresse/téléphone sur les dernières lignes
    text = _strip_trailing_signature(text)
    return text.strip()


def _strip_trailing_signature(text: str) -> str:
    lines = text.splitlines()
    # coupe à partir d'une ligne « Cordialement / Bien à vous / Regards... » suivie de peu de lignes
    salutations = ("cordialement", "bien à vous", "bien cordialement", "meilleures salutations",
                   "regards", "best regards", "kind regards", "mit freundlichen grüßen",
                   "freundliche grüße", "vriendelijke groet", "met vriendelijke groet",
                   "saludos cordiales", "un saludo", "cordiali saluti", "distinti saluti")
    for i, line in enumerate(lines):
        if line.strip().lower().rstrip(",.") in salutations and len(lines) - i <= 6:
            return "\n".join(lines[:i]).strip()
    return text.strip()


def is_auto_reply(msg: ParsedReply, raw_headers: dict | None = None) -> bool:
    subject = msg.subject.lower()
    autos = ("out of office", "automatic reply", "réponse automatique", "abwesenheit",
             "weg van kantoor", "fuera de la oficina", "risposta automatica")
    return any(a in subject for a in autos)


def is_yes_no_isolated(cleaned: str) -> str | None:
    """'oui'/'non' isolé(s) : retourne le mot, sinon None."""
    words = re.findall(r"[a-zàâéèêëîïôöùûüç]+", cleaned.lower())
    if words in (["oui"], ["non"], ["yes"], ["no"], ["si"], ["ja"], ["nee"], ["sí"]):
        return words[0]
    if len(words) <= 2 and words and words[0] in {"oui", "non", "yes", "no", "ja", "nee", "si", "sí"}:
        return words[0]
    return None


def classify_reply_text(cleaned: str) -> str:
    """Verdict déterministe (piège du oui/non compris), sans IA.

    Un « Non » clair soutenu par une négation sur les céréales vaut
    CONFIRMED_100_GRASS ; un oui/non isolé vaut AMBIGUOUS_NEEDS_HUMAN.
    """
    low = " " + (cleaned or "").lower() + " "
    plain = low.strip(" .\n")
    if plain in STOP_WORDS or re.search(r"\bstop\b", low):
        if len(plain.split()) <= 8:
            return "STOP"
    words = re.findall(r"[^\s.,;:!?]+", low)
    if len(words) <= 2:
        first = words[0].strip("\"'«»") if words else ""
        if first in {"oui", "non", "yes", "no", "ja", "nee", "si", "sí"}:
            return "AMBIGUOUS_NEEDS_HUMAN"
    has_grain = any(g in low for g in GRAIN_WORDS)
    has_negation = any(n in low for n in NEGATION_WORDS)
    has_life = any(l in low for l in LIFE_WORDS)
    starts_no = bool(re.match(r"\s*(non|no|nein|nee|no,\s|non,)\b", low))
    if has_grain and ("aucune céréale" in low or "no grain" in low or "never" in low
                      or "ohne getreide" in low or "kein getreide" in low
                      or "geen granen" in low or "zonder granen" in low
                      or "sin cereales" in low or "senza cereali" in low
                      or "jamais de céréales" in low or "jamais de cereales" in low
                      or "aucun grain" in low or "no recibe" in low):
        return "CONFIRMED_100_GRASS"
    if has_grain and has_negation and has_life:
        return "CONFIRMED_100_GRASS"
    if starts_no and has_grain and has_negation:
        return "CONFIRMED_100_GRASS"
    if starts_no and has_life and not has_grain:
        return "CONFIRMED_100_GRASS"
    # usage affirmé de céréales/concentrés
    usage_patterns = [
        "grain-finished", "grain finished", "engraissés aux céréales", "engraisses aux cereales",
        "avec nos céréales", "donnons du grain", "recevons du grain", "fed grain",
        "receives grain", "receive grain", "getreideendmast", "mit getreide gemästet",
        "met granen afgemest", "con cereales", "con cereali", "un peu d'orge",
        "un poco de cebada", "grain before slaughter", "grain avant", "ja,",  # oui + explication suit ci-dessous
    ]
    if has_grain and not has_negation and any(p in low for p in usage_patterns):
        return "USES_GRAIN_REJECTED"
    if has_grain and not has_negation and re.search(r"\b(oui|yes|ja|sí|si)\b", low):
        return "USES_GRAIN_REJECTED"
    if has_grain and not has_negation and ("céréales" in low or "grain" in low
                                            or "getreide" in low):
        return "USES_GRAIN_REJECTED"
    return "AMBIGUOUS_NEEDS_HUMAN"


def extract_ref_id(text: str) -> int | None:
    m = REF_RE.search(text or "")
    return int(m.group(1)) if m else None


def attach_reply(reply: ParsedReply, db=None,
                 known_message_ids: dict[str, int] | None = None,
                 known_senders: dict[str, int] | None = None) -> ReplyAction:
    """Rattache par In-Reply-To/References, puis [Ref: #EGP-id]. Expéditeur différent
    de l'adresse contactée : revue humaine (04 §8.4-2)."""
    producer_id: int | None = None
    ids = known_message_ids or {}
    for mid in [reply.in_reply_to, *reply.references]:
        if mid and mid in ids:
            producer_id = ids[mid]
            break
    if producer_id is None:
        producer_id = extract_ref_id(reply.subject) or extract_ref_id(reply.body[:2000])
    needs_human = False
    if producer_id is not None and known_senders:
        expected = known_senders.get(producer_id)
        if expected and expected.lower() not in reply.sender.lower():
            needs_human = True
    if producer_id is None:
        return ReplyAction(None, "UNMATCHED", needs_human=True)
    if is_auto_reply(reply):
        return ReplyAction(producer_id, "AUTO_REPLY", needs_human=needs_human)
    verdict = classify_reply_text(reply.cleaned)
    quote = reply.cleaned.splitlines()[0][:300] if reply.cleaned else ""
    return ReplyAction(producer_id, verdict, needs_human=needs_human or verdict == "AMBIGUOUS_NEEDS_HUMAN",
                       quote=quote)


def process_replies(replies: list[ParsedReply], db=None, *, dry_run: bool = False,
                    seen_message_ids: set[str] | None = None,
                    known_message_ids: dict[str, int] | None = None,
                    known_senders: dict[str, int] | None = None,
                    ai_classifier: Callable[[str], str] | None = None,
                    hash_fn: Callable[[str], str] | None = None) -> list[ReplyAction]:
    """Traite chaque réponse une seule fois. En dry-run : aucun effet de bord."""
    seen = set(seen_message_ids or set())
    actions: list[ReplyAction] = []
    for reply in replies:
        if reply.message_id and reply.message_id in seen:
            actions.append(ReplyAction(None, "DUPLICATE"))
            continue
        if reply.message_id:
            seen.add(reply.message_id)
        action = attach_reply(reply, db, known_message_ids, known_senders)
        # Piège du oui/non : l'IA ne peut pas contredire un oui/non isolé.
        if action.producer_id is not None and ai_classifier is not None \
                and is_yes_no_isolated(reply.cleaned) is None:
            ai_verdict = ai_classifier(reply.cleaned)
            if ai_verdict in {"CONFIRMED_100_GRASS", "USES_GRAIN_REJECTED"} \
                    and action.verdict == "AMBIGUOUS_NEEDS_HUMAN":
                action = ReplyAction(action.producer_id, ai_verdict, action.needs_human,
                                     action.quote)
        if not dry_run and action.producer_id is not None and db is not None:
            _apply_action(db, action, reply, hash_fn)
        actions.append(action)
        log.info("réponse rattachement id=%s verdict=%s humain=%s",
                 action.producer_id, action.verdict, action.needs_human)
    return actions


def _apply_action(db, action: ReplyAction, reply: ParsedReply,
                  hash_fn: Callable[[str], str] | None) -> None:
    if action.producer_id is None:
        return
    if action.verdict == "STOP" and hash_fn is not None:
        db.execute(
            "insert into public.suppression_list (value_hash, kind, reason) "
            "values (%s, 'EMAIL', 'OPT_OUT') on conflict (value_hash) do nothing",
            (hash_fn(reply.sender),),
        )
    db.execute(
        "update public.contact_history set reply_received_at = now(), reply_message_id = %s, "
        "reply_raw_text = %s, ai_verdict = %s, ai_extracted_quote = %s "
        "where producer_id = %s order by sent_at desc limit 1",
        (reply.message_id, reply.cleaned[:200000],
         action.verdict if action.verdict in
         {"CONFIRMED_100_GRASS", "USES_GRAIN_REJECTED", "AMBIGUOUS_NEEDS_HUMAN"} else None,
         action.quote, action.producer_id),
    )
    if action.needs_human:
        db.execute(
            "update public.producers set review_required = true, "
            "review_reason = 'REPLY_TO_REVIEW' where id = %s",
            (action.producer_id,),
        )


def _load_known_maps(db) -> tuple[dict[str, int], dict[str, int]]:
    message_ids = {r["message_id"]: r["producer_id"] for r in db.fetchall(
        "select message_id, producer_id from public.contact_history "
        "where message_id is not null")}
    senders = {r["id"]: (r.get("public_email") or "") for r in db.fetchall(
        "select id, public_email from public.producers where public_email is not null")}
    return message_ids, senders


def fetch_unseen(settings, *, mailbox_factory=None) -> list[ParsedReply]:
    """Relève IMAP (une fois) ; jamais d'ouverture de pièce jointe par programme."""
    import imaplib

    replies: list[ParsedReply] = []
    if mailbox_factory is not None:
        box = mailbox_factory()
    else:
        box = imaplib.IMAP4_SSL(settings.imap_host or "", settings.imap_port)
        box.login(settings.imap_user or "", settings.imap_password or "")
    try:
        box.select("INBOX")
        _typ, data = box.search(None, "UNSEEN")
        for num in (data[0].split() if data and data[0] else []):
            _typ, fetched = box.fetch(num, "(RFC822)")
            if fetched and fetched[0] is not None:
                raw = fetched[0][1] if isinstance(fetched[0], tuple) else b""
                replies.append(parse_raw_email(raw))
    finally:
        try:
            box.close()
        except Exception:
            pass
        try:
            box.logout()
        except Exception:
            pass
    return replies


def process_inbox_with_settings(db, settings, *, dry_run: bool = False,
                                mailbox_factory=None, ai_classifier=None) -> int:
    if db is None:
        return 0
    if dry_run:
        log.info("EMAILS réception dry-run : aucune relève, aucun envoi")
        return 0
    replies = fetch_unseen(settings, mailbox_factory=mailbox_factory)
    known_ids, known_senders = _load_known_maps(db)
    seen = {mid for mid in known_ids}
    # reply_message_id déjà traités : la base a la contrainte unique, on filtre avant.
    fresh = [r for r in replies if not r.message_id or r.message_id not in seen]
    actions = process_replies(fresh, db, known_message_ids=known_ids,
                              known_senders=known_senders, ai_classifier=ai_classifier,
                              hash_fn=lambda v: hash_value(v, settings.hash_pepper))
    return len(actions)
