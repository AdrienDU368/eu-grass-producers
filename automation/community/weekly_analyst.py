"""Analyste communautaire : rapport du dimanche en français simple (04 §10).

Aucune donnée de ferme dans le rapport ni dans le heartbeat (R14) : compteurs
et identifiants numériques uniquement. Le robot propose, il ne modifie jamais
une fiche sur la seule parole d'un visiteur (R15).

CLI : python -m automation.community.weekly_analyst [--dry-run]
"""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import date

from automation.community.barometer import build_barometer, barometer_to_csv, barometer_to_svg

log = logging.getLogger("analyst")


def build_weekly_report(*, counts: dict, quotas: dict | None = None,
                        service_tests: dict | None = None, country_stats: dict | None = None,
                        dictionary_notes: list[str] | None = None,
                        today: date | None = None) -> str:
    """Rapport hebdomadaire (compteurs uniquement)."""
    today = today or date.today()
    quotas = quotas or {}
    tests = service_tests or {}
    barometer = build_barometer(country_stats or {})
    lines = [
        f"Rapport EU Grass Producers — semaine du {today.isoformat()}",
        "",
        "1. À décider",
        f"- Revues en attente : {counts.get('reviews_pending', 0)}",
        f"- Signalements non traités : {counts.get('feedback_new', 0)}",
        f"- Ré-évaluations en attente : {counts.get('reevaluations_pending', 0)}",
        f"- Demandes de suppression en attente : {counts.get('deletions_pending', 0)}",
        "",
        "2. Cette semaine",
        f"- Fermes trouvées : {counts.get('found', 0)}",
        f"- Fermes publiées : {counts.get('published', 0)}",
        f"- Fermes refusées : {counts.get('rejected', 0)}",
        f"- Fermes suspendues : {counts.get('suspended', 0)}",
        f"- Régions explorées : {counts.get('regions_explored', 0)} / {counts.get('regions_total', 244)}",
        "",
        "3. Santé",
    ]
    for service, used in sorted(quotas.items()):
        lines.append(f"- {service} : {used} appels comptés")
    lines += [
        f"- Dernière sauvegarde : {counts.get('last_backup', 'non renseignée')}",
        "",
        "4. Test des services",
    ]
    if tests:
        for name, ok in sorted(tests.items()):
            lines.append(f"- {name} : {'disponible' if ok else 'indisponible'}")
    else:
        lines.append("- Aucun test renseigné cette semaine.")
    lines += [
        "",
        "5. Demandes des visiteurs",
        f"- Recherches sans résultat : {counts.get('searches_without_result', 0)}",
        f"- Idées reçues : {counts.get('feedback_ideas', 0)}",
        "- Améliorations proposées : relire les idées ci-dessus (3 au plus).",
        "",
        "6. Dictionnaire de recherche",
    ]
    for note in (dictionary_notes or ["Aucun changement cette semaine."]):
        lines.append(f"- {note}")
    lines += [
        "",
        "7. Trimestre — Observatoire",
        f"- Fermes analysées : {barometer['analysed_total']} "
        f"(seuil de publication : 30).",
    ]
    if barometer["sufficient_sample"]:
        lines.append("- Observatoire publiable : CSV et SVG joints au rapport "
                     "(mention de la source incluse).")
    else:
        lines.append("- Échantillon insuffisant : aucun chiffre publié.")
    lines.append("- Rappel trimestriel : essayer une restauration de sauvegarde.")
    return "\n".join(lines) + "\n"


def test_services(settings, quota) -> dict[str, bool]:
    """Sonnette de service : présence de clé + quota disponible (aucun appel réel).

    Le vrai test d'appel se fait dans les robots eux-mêmes ; ici on signale
    seulement la configuration, sans donnée de ferme.
    """
    return {
        "GEMINI": bool(settings.gemini_api_key),
        "GROQ": bool(settings.groq_api_key),
        "OPENROUTER": bool(settings.openrouter_api_key),
        "BRIGHT_DATA": bool(settings.bright_data_api_key),
        "EXA": bool(settings.exa_api_key),
        "TAVILY": bool(settings.tavily_api_key),
        "FIRECRAWL": bool(settings.firecrawl_api_key),
        "BASE": bool(settings.database_url_robot),
    }


def run_analyst(db, settings, *, dry_run: bool = False, send_report=None) -> dict:
    counts = {"reviews_pending": 0, "feedback_new": 0, "found": 0, "published": 0,
              "regions_explored": 0, "regions_total": 244, "analysed": 0}
    country_stats: dict = {}
    if db is not None:
        row = db.fetchone("select count(*) as n from public.producers where review_required")
        counts["reviews_pending"] = int(row["n"]) if row else 0
        row = db.fetchone("select count(*) as n from public.user_feedback where state = 'NEW'")
        counts["feedback_new"] = int(row["n"]) if row else 0
        row = db.fetchone("select count(*) as n from public.producers where status = 'PUBLISHED'")
        counts["published"] = int(row["n"]) if row else 0
        for r in db.fetchall(
                "select country_code, published, analysed, regions_total, regions_explored "
                "from export.country_stats"):
            country_stats[r["country_code"]] = r
    report = build_weekly_report(counts=counts, country_stats=country_stats)
    barometer = build_barometer(country_stats)
    attachments = {}
    if barometer["sufficient_sample"]:
        attachments = {"barometre.csv": barometer_to_csv(barometer),
                       "barometre.svg": barometer_to_svg(barometer)}
    if not dry_run and send_report is not None:
        send_report(report, attachments)
    return {"report": report, "attachments": attachments,
            "sufficient_sample": barometer["sufficient_sample"]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ANALYST")
    parser.add_argument("--dry-run", action="store_true",
                        help="affiche le rapport, n'envoie aucun e-mail")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    from automation.core.settings import Settings

    settings = Settings.from_env()
    if args.dry_run and not settings.database_url_robot:
        report = build_weekly_report(counts={})
        print(report)
        log.info("ANALYST dry-run : rapport affiché, aucun e-mail envoyé")
        return 0
    from automation.core.database import connect
    from automation.core.heartbeat import send_heartbeat
    from automation.core.lock import db_lock, robot_lock

    db = connect(settings.database_url_robot)
    try:
        with robot_lock(db_lock(db, "ANALYST")) as got:
            if not got:
                log.info("ANALYST : un autre robot écrit déjà, sortie sans erreur")
                return 0
            result = run_analyst(db, settings, dry_run=args.dry_run)
            if args.dry_run:
                print(result["report"])
            log.info("ANALYST terminé : échantillon suffisant=%s",
                     result["sufficient_sample"])
            send_heartbeat(settings.heartbeat_url, dry_run=args.dry_run)
            return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
