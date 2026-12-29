"""Export des données publiques vers site/.data/ — robot PUBLISH (04 §12).

Formats écrits (lus par le site Astro, site/src/types/producer.ts) :
  - site/.data/producers.json          : tableau PublicProducer
    (slug, farm_name, country_code, nuts2_code, region_name, commune, lat, lng,
     species, products, farming_modes, direct_sale, online_order, delivery,
     farm_stay, farm_stay_types, validation_mode, label_names,
     last_verified_at, last_written_confirmation_at, published_at, stock_out_until)
    SANS e-mail, téléphone, adresse complète ni citation (R19, 03 §6.2-5).
  - site/.data/producers-detail.json   : tableau PublicProducerDetail complet
    (avec preuves) — sert uniquement à fabriquer les pages, dossier gitignored.
  - site/.data/stats.json              : objet Stats (generated_at, published_total,
    by_country, by_region, by_validation_mode, regions_total, regions_explored,
    analysed_total).
  - site/.data/badges.json             : objet {slug: bool actif}.

Contrôles : uniquement des lignes PUBLISHED ; alerte/blocage si chute > 20 % ;
total de fichiers projeté < 16 000 ; dossier temporaire toujours nettoyé.

CLI : python -m automation.publishing.export_site_data [--dry-run] [--data-dir DIR]
"""
from __future__ import annotations

import argparse
import json
import logging
import shutil
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

log = logging.getLogger("publish")

MAX_FILES = 16000
DROP_ALERT_RATIO = 0.20
# champs interdits dans producers.json (03 §6.2-5)
FORBIDDEN_PUBLIC_KEYS = {"public_email", "public_phone", "address", "evidence", "quote"}


class ExportBlocked(Exception):
    pass


def _iso(value) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).isoformat()
    return str(value)


def to_public_producer(row: dict) -> dict:
    """Ligne export.public_producers -> PublicProducer (sans données sensibles)."""
    labels = sorted({e.get("label") for e in (row.get("evidence") or [])
                     if isinstance(e, dict) and e.get("label")})
    return {
        "slug": row.get("slug"),
        "farm_name": row.get("farm_name"),
        "country_code": row.get("country_code"),
        "nuts2_code": row.get("nuts2_code"),
        "region_name": row.get("region_name"),
        "commune": row.get("commune"),
        "lat": row.get("lat"),
        "lng": row.get("lng"),
        "species": row.get("species") or [],
        "products": row.get("products") or [],
        "farming_modes": row.get("farming_modes") or [],
        "direct_sale": row.get("direct_sale") or "UNKNOWN",
        "online_order": row.get("online_order") or "UNKNOWN",
        "delivery": row.get("delivery") or "UNKNOWN",
        "farm_stay": row.get("farm_stay") or "UNKNOWN",
        "farm_stay_types": row.get("farm_stay_types") or [],
        "validation_mode": row.get("validation_mode"),
        "label_names": labels,
        "last_verified_at": _iso(row.get("last_verified_at")),
        "last_written_confirmation_at": _iso(row.get("last_written_confirmation_at")),
        "published_at": _iso(row.get("published_at")),
        "stock_out_until": _iso(row.get("stock_out_until")),
    }


def to_detail(row: dict) -> dict:
    detail = dict(row)
    for key in ("last_verified_at", "last_written_confirmation_at", "published_at",
                "stock_out_until"):
        detail[key] = _iso(detail.get(key))
    return detail


def build_stats(rows: list[dict], country_stats: list[dict], *,
                now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    by_country = {}
    for cs in country_stats:
        by_country[cs["country_code"]] = {
            "published": int(cs.get("published") or 0),
            "analysed": int(cs.get("analysed") or 0),
            "regions_total": int(cs.get("regions_total") or 0),
            "regions_explored": int(cs.get("regions_explored") or 0),
        }
    if not by_country:
        for code, n in Counter(r.get("country_code") for r in rows if r.get("country_code")).items():
            by_country[code] = {"published": n, "analysed": n,
                                "regions_total": 0, "regions_explored": 0}
    return {
        "generated_at": now.isoformat(),
        "published_total": len(rows),
        "by_country": by_country,
        "by_region": dict(Counter(r.get("nuts2_code") for r in rows if r.get("nuts2_code"))),
        "by_validation_mode": dict(Counter(
            r.get("validation_mode") for r in rows if r.get("validation_mode"))),
        "regions_total": sum(v["regions_total"] for v in by_country.values()) or 244,
        "regions_explored": sum(v["regions_explored"] for v in by_country.values()),
        "analysed_total": sum(v["analysed"] for v in by_country.values()),
    }


def projected_file_count(n_producers: int, languages: int = 6) -> int:
    """Pages par fiche et par langue (fiche + pays) + pages fixes : borne de contrôle."""
    return n_producers * languages * 2 + 1000


def validate_export(rows: list[dict], *, previous_total: int | None = None) -> None:
    """Uniquement PUBLISHED, pas de chute > 20 %, fichiers < 16 000 (04 §12)."""
    for row in rows:
        status = row.get("status")
        if status is not None and status != "PUBLISHED":
            raise ExportBlocked(f"ligne non PUBLISHED dans l'export (id={row.get('id')})")
    if previous_total:
        if len(rows) < previous_total * (1 - DROP_ALERT_RATIO):
            raise ExportBlocked(
                f"chute de plus de 20 % : {previous_total} -> {len(rows)} fiches")
    if projected_file_count(len(rows)) >= MAX_FILES:
        raise ExportBlocked(
            f"total de fichiers projeté >= {MAX_FILES} : {projected_file_count(len(rows))}")


def export_rows(producers: list[dict], country_stats: list[dict], badges: dict[str, bool],
                target_dir: Path, *, previous_total: int | None = None,
                now: datetime | None = None) -> dict:
    """Écrit les 4 fichiers via un dossier temporaire ; nettoie même en échec."""
    validate_export(producers, previous_total=previous_total)
    public = [to_public_producer(r) for r in producers]
    for item in public:
        leaked = FORBIDDEN_PUBLIC_KEYS & set(item)
        if leaked:
            raise ExportBlocked(f"champs interdits dans producers.json : {sorted(leaked)}")
    detail = [to_detail(r) for r in producers]
    stats = build_stats(producers, country_stats, now=now)
    tmp = Path(tempfile.mkdtemp(prefix="egp-export-", dir=str(target_dir.parent)
                                if str(target_dir.parent) else None))
    try:
        (tmp / "producers.json").write_text(
            json.dumps(public, ensure_ascii=False), encoding="utf-8")
        (tmp / "producers-detail.json").write_text(
            json.dumps(detail, ensure_ascii=False), encoding="utf-8")
        (tmp / "stats.json").write_text(
            json.dumps(stats, ensure_ascii=False), encoding="utf-8")
        (tmp / "badges.json").write_text(
            json.dumps(badges, ensure_ascii=False), encoding="utf-8")
        target_dir.mkdir(parents=True, exist_ok=True)
        for name in ("producers.json", "producers-detail.json", "stats.json", "badges.json"):
            shutil.move(str(tmp / name), str(target_dir / name))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return stats


def previous_published_total(data_dir: Path) -> int | None:
    stats_file = data_dir / "stats.json"
    if not stats_file.exists():
        return None
    try:
        return int(json.loads(stats_file.read_text(encoding="utf-8")).get("published_total"))
    except Exception:
        return None


def run_export(db, data_dir: Path, *, dry_run: bool = False) -> dict:
    """Exporte depuis les vues export.* ; en dry-run ne touche à aucun fichier."""
    summary = {"published": 0, "dry_run": dry_run}
    if db is None:
        return summary
    producers = db.fetchall("select * from export.public_producers order by slug")
    country_stats = db.fetchall("select * from export.country_stats")
    badge_rows = db.fetchall("select slug, active from export.badges")
    badges = {r["slug"]: bool(r["active"]) for r in badge_rows}
    summary["published"] = len(producers)
    if dry_run:
        validate_export(producers, previous_total=previous_published_total(data_dir))
        log.info("PUBLISH dry-run : %s fiches valides, aucun fichier écrit", len(producers))
        return summary
    stats = export_rows(producers, country_stats, badges, data_dir,
                        previous_total=previous_published_total(data_dir))
    log.info("PUBLISH export terminé : %s fiches", stats["published_total"])
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="PUBLISH")
    parser.add_argument("--dry-run", action="store_true",
                        help="valide l'export sans écrire ni publier")
    parser.add_argument("--data-dir", default="site/.data")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    from automation.core.settings import Settings

    settings = Settings.from_env()
    if args.dry_run and not settings.database_url_robot:
        log.info("PUBLISH dry-run : aucune base, aucun fichier, rien publié")
        return 0
    from automation.core.database import connect
    from automation.core.heartbeat import send_heartbeat
    from automation.core.lock import db_lock, robot_lock

    db = connect(settings.database_url_robot)
    try:
        with robot_lock(db_lock(db, "PUBLISH")) as got:
            if not got:
                log.info("PUBLISH : un autre robot écrit déjà, sortie sans erreur")
                return 0
            try:
                summary = run_export(db, Path(args.data_dir), dry_run=args.dry_run)
            except ExportBlocked as exc:
                # L'ancien site reste en ligne : on signale sans casser (04 §12).
                log.warning("PUBLISH bloqué : %s", exc)
                print(f"PUBLISH blocked: {exc}", file=sys.stderr)
                return 0
            log.info("PUBLISH terminé : %s", summary)
            send_heartbeat(settings.heartbeat_url, dry_run=args.dry_run)
            return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
