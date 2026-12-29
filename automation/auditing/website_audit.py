"""Audit quotidien des fiches PUBLISHED (04 §9, R13) — robot AUDIT.

10 fiches les plus anciennes par dernière tentative ; échec -> record_read_failure ;
empreinte identique -> record_read_success ; empreinte différente -> requalification ;
preuve de plus de 7 ans sans autre preuve valide -> PENDING_EMAIL / PROOF_EXPIRED.
3 échecs sur 3 mois civils distincts -> SUSPENDED / SITE_UNREACHABLE.

CLI : python -m automation.auditing.website_audit [--dry-run] [--limit N]
"""
from __future__ import annotations

import argparse
import logging
import sys
from dataclasses import dataclass
from datetime import date, datetime, timezone

log = logging.getLogger("audit")

AUDIT_SQL = """
select id, website_url, website_content_hash, dead_link_strikes, last_strike_month
from public.producers
where status = 'PUBLISHED' and website_url is not null
order by last_audit_attempt_at asc nulls first limit %s
"""

EXPIRED_SQL = """
select p.id from public.producers p
where p.status = 'PUBLISHED' and not exists (select 1 from public.evidence e
  where e.producer_id = p.id and e.verified_verbatim and e.revoked_at is null
    and e.last_confirmed_at > now() - interval '7 years')
"""


@dataclass
class AuditState:
    producer_id: int
    strikes: int = 0
    last_strike_month: date | None = None
    status: str = "PUBLISHED"


@dataclass
class FailureOutcome:
    strikes: int
    counted: bool  # un seul échec compté par mois civil (R13)
    suspended: bool


def month_of(moment: datetime) -> date:
    return date(moment.astimezone(timezone.utc).year, moment.astimezone(timezone.utc).month, 1)


def apply_read_failure(state: AuditState, now: datetime) -> FailureOutcome:
    """Miroir de public.record_read_failure : 1 échec compté par mois civil."""
    current = month_of(now)
    counted = state.last_strike_month != current
    if counted:
        state.strikes += 1
    state.last_strike_month = current
    suspended = state.strikes >= 3 and state.status == "PUBLISHED"
    if suspended:
        state.status = "SUSPENDED"
    return FailureOutcome(state.strikes, counted, suspended)


def apply_read_success(state: AuditState) -> None:
    state.strikes = 0
    state.last_strike_month = None


def add_years(moment: datetime, years: int) -> datetime:
    try:
        return moment.replace(year=moment.year + years)
    except ValueError:
        return moment.replace(year=moment.year + years, month=2, day=28)


def is_proof_expired(last_confirmed_at: datetime | None, now: datetime) -> bool:
    """Preuve valable 7 ans depuis last_confirmed_at (D13)."""
    if last_confirmed_at is None:
        return True
    return add_years(last_confirmed_at, 7) <= now


def audit_one(state: AuditState, *, read_ok: bool, new_hash: str | None,
              known_hash: str | None, now: datetime,
              has_valid_non_expired_proof: bool = True,
              db=None, requalify=None, dry_run: bool = False) -> str:
    """Applique l'audit d'une fiche. Renvoie l'action entreprise (compteur seulement)."""
    if not read_ok:
        outcome = apply_read_failure(state, now)
        if not dry_run and db is not None:
            db.execute("select public.record_read_failure(%s)", (state.producer_id,))
        return "SUSPENDED" if outcome.suspended else "READ_FAILURE"
    if new_hash is not None and known_hash is not None and new_hash == known_hash:
        apply_read_success(state)
        if not dry_run and db is not None:
            db.execute("select public.record_read_success(%s)", (state.producer_id,))
        return "UNCHANGED"
    # empreinte différente (ou inconnue) : requalification complète
    if not dry_run and requalify is not None:
        requalify(state.producer_id)
    return "REQUALIFIED"


def expire_stale_proofs(db, *, dry_run: bool = False) -> int:
    """PUBLISHED sans preuve vérifiée de moins de 7 ans -> PENDING_EMAIL."""
    if db is None:
        return 0
    rows = db.fetchall(EXPIRED_SQL)
    if dry_run:
        return len(rows)
    for row in rows:
        db.execute(
            "select public.change_status(%s, 'PENDING_EMAIL', 'PROOF_EXPIRED', 'audit', 'ROBOT')",
            (row["id"],),
        )
    return len(rows)


def run_audit(db, reader, *, limit: int = 10, dry_run: bool = False,
              requalify=None) -> dict:
    summary = {"checked": 0, "unchanged": 0, "failures": 0, "requalified": 0, "expired": 0}
    if db is None:
        return summary
    rows = db.fetchall(AUDIT_SQL, (limit,))
    for row in rows:
        state = AuditState(producer_id=row["id"],
                           strikes=row.get("dead_link_strikes") or 0,
                           last_strike_month=row.get("last_strike_month"))
        summary["checked"] += 1
        url = row.get("website_url")
        try:
            page = reader.read(url) if url else None
            read_ok = page is not None and bool(page.text)
        except Exception:
            page, read_ok = None, False
        action = audit_one(state, read_ok=read_ok,
                           new_hash=getattr(page, "content_hash", None),
                           known_hash=row.get("website_content_hash"),
                           now=datetime.now(timezone.utc), db=db,
                           requalify=requalify, dry_run=dry_run)
        log.info("audit id=%s action=%s", row["id"], action)
        if action == "UNCHANGED":
            summary["unchanged"] += 1
        elif action == "REQUALIFIED":
            summary["requalified"] += 1
        else:
            summary["failures"] += 1
    summary["expired"] = expire_stale_proofs(db, dry_run=dry_run)
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="AUDIT")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    from automation.core.settings import Settings

    settings = Settings.from_env()
    if args.dry_run and not settings.database_url_robot:
        log.info("AUDIT dry-run : aucune base, rien contrôlé, rien publié")
        return 0
    from automation.core.database import connect
    from automation.core.heartbeat import send_heartbeat
    from automation.core.lock import db_lock, robot_lock
    from automation.reading.light_reader import LightReader

    db = connect(settings.database_url_robot)
    try:
        with robot_lock(db_lock(db, "AUDIT")) as got:
            if not got:
                log.info("AUDIT : un autre robot écrit déjà, sortie sans erreur")
                return 0
            summary = run_audit(db, LightReader(user_agent=settings.user_agent),
                                limit=args.limit, dry_run=args.dry_run)
            log.info("AUDIT terminé : %s", summary)
            send_heartbeat(settings.heartbeat_url, dry_run=args.dry_run)
            return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
