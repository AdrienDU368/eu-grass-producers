"""Robot DISCOVERY : file par région/langue/espèce (04 §4.1, §5).

Ordre : IN_PROGRESS puis TODO ; les COMPLETED sont reprises au plus tôt 180 jours
après. Une même requête n'est jamais rejouée avant 180 jours. COMPLETED signifie
« recherches prévues effectuées », pas « toutes les fermes trouvées ».

CLI : python -m automation.discovery.regional_search [--dry-run] [--limit N]
Journaux : identifiants numériques et compteurs seulement (R14).
"""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime, timedelta, timezone

import json
from pathlib import Path

from automation.core.checkpoint import CheckpointStore
from automation.core.lock import robot_lock
from automation.core.quota_manager import PausedQuota, quota_manager_for_db
from automation.core.settings import Settings
from automation.discovery.deduplicator import Candidate, Deduplicator
from automation.intelligence.query_generator import build_queries
from automation.discovery.search_engines import (
    BrightDataEngine, ExaEngine, SearchRouter, TavilyEngine,
)
from automation.discovery.source_registry import SourceRegistry

log = logging.getLogger("discovery")
REEXPLORATION_DELAY = timedelta(days=180)


def country_from_nuts(nuts2_code: str | None) -> str:
    """Code pays du projet ; la Grèce s'écrit GR (NUTS Eurostat : EL)."""
    raw = (nuts2_code or "")[:2].upper()
    return "GR" if raw == "EL" else raw


def refresh_public_stats(db, path: Path | str = "site/public/data/stats.json") -> dict | None:
    """Recalcule le fichier public de compteurs (aucun nom de ferme, R14)."""
    if db is None:
        return None
    from automation.publishing.export_site_data import build_stats

    try:
        rows = db.fetchall(
            "select country_code, nuts2_code, validation_mode from export.public_producers")
        country_stats = db.fetchall(
            "select country_code, published, analysed, regions_total, regions_explored "
            "from export.country_stats")
        stats = build_stats(rows, country_stats)
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(target)
        return stats
    except Exception:
        log.info("compteurs publics non recalculés this run")
        return None

QUEUE_SQL = """
select id, nuts2_code, language, species_code, status, last_explored_at
from public.exploration_queue
where status in ('IN_PROGRESS', 'TODO')
   or (status = 'COMPLETED' and last_explored_at < now() - interval '180 days')
order by case status when 'IN_PROGRESS' then 0 when 'TODO' then 1 else 2 end,
         last_explored_at asc nulls first
limit %s
"""


def pick_queue_rows(rows: list[dict], now: datetime, limit: int) -> list[dict]:
    """Filtre de reprise (miroir SQL) : IN_PROGRESS, TODO, puis COMPLETED > 180 j."""
    ordered = sorted(rows, key=lambda r: (
        {"IN_PROGRESS": 0, "TODO": 1, "COMPLETED": 2}.get(r.get("status", "TODO"), 1),
        r.get("last_explored_at") or datetime.min.replace(tzinfo=timezone.utc),
    ))
    out = []
    for row in ordered:
        if row.get("status") == "COMPLETED":
            last = row.get("last_explored_at")
            if last is not None and now - last < REEXPLORATION_DELAY:
                continue
        out.append(row)
        if len(out) >= limit:
            break
    return out


def run_discovery(db, router: SearchRouter, *, limit: int = 1, dry_run: bool = False,
                  deduplicator: Deduplicator | None = None,
                  read_and_qualify: callable | None = None) -> dict:
    """Un passage : au plus `limit` lignes de file. Aucun nom dans les journaux."""
    summary = {"queue_rows": 0, "searches": 0, "hits": 0, "new_candidates": 0,
               "duplicates_skipped": 0, "created": 0, "skipped": 0, "paused": False}
    if db is None:
        return summary
    rows = db.fetchall(QUEUE_SQL, (limit,))
    rows = pick_queue_rows(rows, datetime.now(timezone.utc), limit)
    summary["queue_rows"] = len(rows)
    checkpoint = CheckpointStore(db, "DISCOVERY")
    for row in rows:
        queries = build_queries(row.get("language") or "en",
                                row.get("species_code") or "BOVIN",
                                region_name=row.get("nuts2_code"))
        candidates: list[Candidate] = []
        for query in queries:
            if checkpoint.is_done(f"{row['id']}:{query}"):
                continue  # reprise après interruption : jamais deux fois (04 §17-1)
            summary["searches"] += 1
            try:
                hits = router.search(query, country=(row.get("nuts2_code") or "")[:2])
            except Exception:
                log.info("recherche interrompue queue_id=%s", row.get("id"))
                summary["paused"] = True
                break
            summary["hits"] += len(hits)
            for hit in hits:
                candidates.append(Candidate(
                    url=hit.url,
                    country_code=country_from_nuts(row.get("nuts2_code")),
                    nuts2_code=row.get("nuts2_code"),
                    language=row.get("language"),
                    species_code=row.get("species_code"),
                    queue_id=row.get("id"),
                ))
            if not dry_run:
                checkpoint.mark_done(f"{row['id']}:{query}")
            if summary["paused"]:
                break
        fresh = deduplicator.filter_new(candidates) if deduplicator else candidates
        summary["duplicates_skipped"] += len(candidates) - len(fresh)
        summary["new_candidates"] += len(fresh)
        if read_and_qualify is not None and not dry_run:
            for cand in fresh:
                outcome = read_and_qualify(cand)
                action = getattr(outcome, "action", None) if outcome is not None else None
                if action == "PAUSE":
                    summary["paused"] = True
                    break
                if action and str(action).startswith("CREATED"):
                    summary["created"] += 1
                elif action:
                    summary["skipped"] += 1
        if not dry_run and not summary["paused"]:
            db.execute(
                "update public.exploration_queue set status = 'COMPLETED', "
                "last_explored_at = now(), producers_found_count = producers_found_count + %s "
                "where id = %s",
                (len(fresh), row.get("id")),
            )
        if summary["paused"]:
            break
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="DISCOVERY")
    parser.add_argument("--dry-run", action="store_true",
                        help="affiche les compteurs, n'écrit rien, ne publie rien")
    parser.add_argument("--limit", type=int, default=1)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    settings = Settings.from_env()
    if args.dry_run and not settings.database_url_robot:
        log.info("DISCOVERY dry-run : aucune base, rien à explorer, rien publié")
        return 0
    from automation.core.database import connect
    from automation.core.heartbeat import send_heartbeat
    from automation.core.lock import db_lock

    db = connect(settings.database_url_robot)
    try:
        quota = quota_manager_for_db(db)
        router = SearchRouter([
            BrightDataEngine(settings.bright_data_api_key, quota),
            ExaEngine(settings.exa_api_key, quota),
            TavilyEngine(settings.tavily_api_key, quota),
        ])
        with robot_lock(db_lock(db, "DISCOVERY")) as got:
            if not got:
                log.info("DISCOVERY : un autre robot écrit déjà, sortie sans erreur")
                return 0
            try:
                dedup = Deduplicator.from_db(db, settings.hash_pepper)
                read_and_qualify = None
                if not args.dry_run:
                    from automation.intelligence.llm_client import LlmClient
                    from automation.qualification.pipeline import process_candidate
                    from automation.reading.firecrawl_reader import FirecrawlReader
                    from automation.reading.light_reader import default_resolver

                    llm = LlmClient(settings, quota)
                    firecrawl = (
                        FirecrawlReader(
                            settings.firecrawl_api_key,
                            lambda s, m, amount: quota.reserve(s, m, amount),
                            resolver=default_resolver,
                        )
                        if settings.firecrawl_api_key else None
                    )

                    def read_and_qualify(cand):
                        return process_candidate(
                            db, settings, cand, llm=llm, firecrawl_reader=firecrawl)

                summary = run_discovery(db, router, limit=args.limit,
                                        dry_run=args.dry_run, deduplicator=dedup,
                                        read_and_qualify=read_and_qualify)
                if not args.dry_run:
                    refresh_public_stats(db)
            except PausedQuota:
                log.info("DISCOVERY PAUSED_QUOTA")
                try:
                    refresh_public_stats(db)
                except Exception:
                    pass
                send_heartbeat(settings.heartbeat_url, dry_run=args.dry_run)
                return 0
            log.info("DISCOVERY terminé : %s", summary)
            send_heartbeat(settings.heartbeat_url, dry_run=args.dry_run)
            return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
