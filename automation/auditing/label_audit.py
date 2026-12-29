"""Robot mensuel des labels (04 §11) — LABELS.

Cahier des charges modifié (empreinte différente) : grain_policy repasse à UNKNOWN
jusqu'à validation humaine, fiches concernées en revue. Appartenance recontrôlée.

CLI : python -m automation.auditing.label_audit [--dry-run]
"""
from __future__ import annotations

import argparse
import logging
import sys

log = logging.getLogger("labels")


def decide_label_change(old_hash: str | None, new_hash: str | None) -> str:
    """UNCHANGED | CHANGED | UNKNOWN_HASH selon la comparaison d'empreintes."""
    if not old_hash or not new_hash:
        return "UNKNOWN_HASH"
    return "UNCHANGED" if old_hash == new_hash else "CHANGED"


def downgrade_actions(label_id: int, producers_affected: list[int]) -> list[dict]:
    """Actions à appliquer quand un cahier des charges change (ids seulement)."""
    actions = [{
        "type": "SET_GRAIN_POLICY",
        "label_id": label_id,
        "grain_policy": "UNKNOWN",
    }]
    for pid in producers_affected:
        actions.append({"type": "REQUIRE_REVIEW", "producer_id": pid,
                        "reason": "LABEL_SPEC_CHANGED"})
    return actions


def run_label_audit(db, read_spec_hash, *, dry_run: bool = False) -> dict:
    """read_spec_hash(url) -> empreinte du cahier des charges lu aujourd'hui."""
    summary = {"labels_checked": 0, "changed": 0, "affected_producers": 0}
    if db is None:
        return summary
    labels = db.fetchall(
        "select id, spec_url, spec_content_hash from public.labels "
        "where spec_url is not null"
    )
    for label in labels:
        summary["labels_checked"] += 1
        try:
            new_hash = read_spec_hash(label["spec_url"])
        except Exception:
            continue
        if decide_label_change(label.get("spec_content_hash"), new_hash) != "CHANGED":
            continue
        summary["changed"] += 1
        affected = db.fetchall(
            "select producer_id from public.evidence where label_id = %s "
            "and kind = 'STRICT_LABEL_CERTIFIED'",
            (label["id"],),
        )
        summary["affected_producers"] += len(affected)
        if dry_run:
            continue
        db.execute("update public.labels set grain_policy = 'UNKNOWN', "
                   "last_checked_at = now() where id = %s", (label["id"],))
        for row in affected:
            db.execute(
                "update public.producers set review_required = true, "
                "review_reason = 'LABEL_SPEC_CHANGED' where id = %s",
                (row["producer_id"],),
            )
        log.info("label id=%s modifié : %s fiches en revue", label["id"], len(affected))
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="LABELS")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    from automation.core.settings import Settings

    settings = Settings.from_env()
    if args.dry_run and not settings.database_url_robot:
        log.info("LABELS dry-run : aucune base, aucun label modifié")
        return 0
    from automation.core.database import connect
    from automation.core.heartbeat import send_heartbeat
    from automation.core.lock import db_lock, robot_lock
    from automation.reading.light_reader import LightReader
    from automation.qualification.ai_qualifier import text_hash

    reader = LightReader(user_agent=settings.user_agent)

    def read_spec_hash(url: str) -> str:
        return text_hash(reader.read(url).text)

    db = connect(settings.database_url_robot)
    try:
        with robot_lock(db_lock(db, "LABELS")) as got:
            if not got:
                log.info("LABELS : un autre robot écrit déjà, sortie sans erreur")
                return 0
            summary = run_label_audit(db, read_spec_hash, dry_run=args.dry_run)
            log.info("LABELS terminé : %s", summary)
            send_heartbeat(settings.heartbeat_url, dry_run=args.dry_run)
            return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
