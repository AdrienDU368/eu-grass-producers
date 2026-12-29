"""Liens uniques des éleveurs (04 §8.5) : hash seul en base, 24 h, usage unique.

Hors règle des 5 ans : kind = MAGIC_LINK, car l'éleveur le demande lui-même.
2 demandes par fiche et par jour au plus.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

TOKEN_TTL = timedelta(hours=24)
MAX_REQUESTS_PER_DAY = 2


def token_hash(token: str, pepper: str | None = None) -> str:
    return hmac.new((pepper or "").encode(), token.encode(), hashlib.sha256).hexdigest()


@dataclass
class MagicLinkRecord:
    id: int | None
    producer_id: int
    token_hash: str | None = None
    requested_at: datetime | None = None
    expires_at: datetime | None = None
    used_at: datetime | None = None


def create_magic_link(producer_id: int, now: datetime,
                      pepper: str | None = None) -> tuple[str, MagicLinkRecord]:
    """Crée le jeton ; seul son HMAC est destiné à la base (04 §8.5-4)."""
    token = secrets.token_urlsafe(32)
    record = MagicLinkRecord(id=None, producer_id=producer_id,
                             token_hash=token_hash(token, pepper), requested_at=now,
                             expires_at=now + TOKEN_TTL, used_at=None)
    return token, record


def hash_matches(token: str, record: MagicLinkRecord, pepper: str | None = None) -> bool:
    if not record.token_hash:
        return False
    return hmac.compare_digest(token_hash(token, pepper), record.token_hash)


def is_usable(record: MagicLinkRecord, now: datetime) -> bool:
    """Valide 24 h, une seule utilisation ; l'ouverture de page ne consomme pas."""
    if record.used_at is not None:
        return False
    if record.expires_at is not None and now > record.expires_at:
        return False
    return True


def consume(record: MagicLinkRecord, now: datetime,
            pepper: str | None = None, token: str | None = None) -> bool:
    """Marque utilisé si le jeton correspond et est encore valide. Une seule fois."""
    if token is not None and not hash_matches(token, record, pepper):
        return False
    if not is_usable(record, now):
        return False
    record.used_at = now
    return True


def validate_token(token: str, record: MagicLinkRecord, now: datetime,
                   pepper: str | None = None) -> bool:
    return hash_matches(token, record, pepper) and is_usable(record, now)


def can_request(requests_today: int) -> bool:
    return requests_today < MAX_REQUESTS_PER_DAY


def count_requests_today(records: list[MagicLinkRecord], producer_id: int,
                         now: datetime) -> int:
    return sum(1 for r in records
               if r.producer_id == producer_id and r.requested_at is not None
               and r.requested_at.date() == now.date())


class MagicLinkStore:
    """Magasin mémoire (tests) — même contrat que la table magic_links."""

    def __init__(self, pepper: str | None = None):
        self.pepper = pepper
        self.records: list[MagicLinkRecord] = []
        self._seq = 0

    def request(self, producer_id: int, now: datetime) -> tuple[str, MagicLinkRecord] | None:
        """None si la limite de 2 demandes/jour/fiche est atteinte."""
        if not can_request(count_requests_today(self.records, producer_id, now)):
            return None
        token, record = create_magic_link(producer_id, now, self.pepper)
        self._seq += 1
        record.id = self._seq
        self.records.append(record)
        return token, record

    def find_by_token(self, token: str) -> MagicLinkRecord | None:
        for record in self.records:
            if hash_matches(token, record, self.pepper):
                return record
        return None

    def redeem(self, token: str, now: datetime) -> MagicLinkRecord | None:
        record = self.find_by_token(token)
        if record is None or not consume(record, now, self.pepper, token):
            return None
        return record
