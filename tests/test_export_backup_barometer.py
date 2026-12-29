"""Export site, sauvegarde, observatoire (04 §9, §11, §12 ; 03 §9)."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from automation.backup.backup import MIN_BACKUP_BYTES, BackupFailed, prune_old_backups, run_backup
from automation.community.barometer import (
    SOURCE_MENTION, build_barometer, barometer_to_csv, barometer_to_svg,
)
from automation.publishing.export_site_data import (
    ExportBlocked, export_rows, run_export, to_public_producer,
)

NOW = datetime(2027, 6, 1, tzinfo=timezone.utc)


def _row(i=1, status=None):
    row = {
        "id": i, "slug": f"ferme-fictive-{i}", "farm_name": "Ferme Fictive",
        "country_code": "FR", "nuts2_code": "FR10", "region_name": "Exemple",
        "commune": "Exempletown", "postal_code": "75000",
        "address": "1 rue Fictive, Exempletown",
        "lat": 48.85, "lng": 2.35, "website_url": "https://exemple.invalid",
        "public_email": "contact@ferme-fictive-exemple.invalid",
        "public_phone": "0102030405",
        "source_language": "fr", "species": ["BOVIN"], "products": ["VIANDE"],
        "farming_modes": [], "direct_sale": "YES", "online_order": "UNKNOWN",
        "delivery": "NO", "farm_stay": "UNKNOWN", "farm_stay_types": [],
        "validation_mode": "EXPLICIT_WEB_PROOF",
        "evidence": [{"kind": "EXPLICIT_WEB_PROOF", "quote": "citation fictive",
                      "label": "Label Fictif"}],
        "last_verified_at": NOW, "published_at": NOW,
        "last_written_confirmation_at": None, "stock_out_until": None,
    }
    if status:
        row["status"] = status
    return row


def test_producers_json_sans_donnees_personnelles():
    public = to_public_producer(_row())
    for forbidden in ("public_email", "public_phone", "address", "evidence", "quote"):
        assert forbidden not in public
    assert public["label_names"] == ["Label Fictif"]


def test_export_ecrit_les_4_fichiers(tmp_path):
    target = tmp_path / ".data"
    stats = export_rows([_row(1), _row(2)],
                        [{"country_code": "FR", "published": 2, "analysed": 5,
                          "regions_total": 27, "regions_explored": 3}],
                        {"ferme-fictive-1": True, "ferme-fictive-2": False},
                        target, now=NOW)
    assert stats["published_total"] == 2
    assert stats["regions_total"] == 27
    producers = json.loads((target / "producers.json").read_text())
    assert len(producers) == 2
    assert "contact@" not in json.dumps(producers)
    badges = json.loads((target / "badges.json").read_text())
    assert badges == {"ferme-fictive-1": True, "ferme-fictive-2": False}
    detail = json.loads((target / "producers-detail.json").read_text())
    assert detail[0]["evidence"][0]["quote"] == "citation fictive"


def test_export_refuse_non_published_et_nettoie(tmp_path):
    target = tmp_path / ".data"
    with pytest.raises(ExportBlocked):
        export_rows([_row(1, status="CANDIDATE")], [], {}, target)
    leftovers = list(tmp_path.glob("egp-export-*"))
    assert leftovers == []  # dossier temporaire nettoyé même en échec
    assert not (target / "producers.json").exists()


def test_export_bloque_chute_20_pourcent():
    rows = [_row(i) for i in range(1, 8)]  # 7 au lieu de 10 : -30 %
    with pytest.raises(ExportBlocked):
        export_rows(rows, [], {}, Path("/tmp/egp-jamais"), previous_total=10)


def test_export_dry_run_n_ecrit_rien(tmp_path):
    class DB:
        def fetchall(self, sql, params=()):
            if "public_producers" in sql:
                return [_row(1)]
            if "country_stats" in sql:
                return []
            return [{"slug": "ferme-fictive-1", "active": True}]

    summary = run_export(DB(), tmp_path / ".data", dry_run=True)
    assert summary["published"] == 1
    assert not (tmp_path / ".data").exists()


def test_backup_dry_run_sans_appel():
    calls = []
    result = run_backup(database_url="postgres://fictif", passphrase="",
                        directory=Path("/tmp"), dry_run=True,
                        runner=lambda c, env=None: calls.append(c) or 0)
    assert result["dry_run"] is True
    assert calls == []


def test_backup_fichier_vide_ou_petit_echec(tmp_path):
    def fake_runner(command, env=None):
        # pg_dump écrit un fichier minuscule, puis tout le reste « passe »
        if command[0] == "pg_dump":
            Path(command[command.index("-f") + 1]).write_bytes(b"x")
        else:
            out = command[command.index("-o") + 1]
            Path(out).write_bytes(b"x" * 4096)
        return 0

    with pytest.raises(BackupFailed):
        run_backup(database_url="postgres://fictif", passphrase="x",
                   directory=tmp_path, runner=fake_runner,
                   which=lambda name: "/usr/bin/gpg")

    def empty_runner(command, env=None):
        target = Path(command[command.index("-f") + 1]) if "-f" in command \
            else Path(command[command.index("-o") + 1])
        target.write_bytes(b"")
        return 0

    with pytest.raises(BackupFailed):
        run_backup(database_url="postgres://fictif", passphrase="x",
                   directory=tmp_path, runner=empty_runner,
                   which=lambda name: "/usr/bin/gpg",
                   now=NOW + timedelta(days=1))


def test_backup_retention_8_semaines(tmp_path):
    now = datetime(2027, 6, 1, tzinfo=timezone.utc)
    old = tmp_path / "egp-20270101.dump.gpg"
    recent = tmp_path / "egp-20270601.dump.gpg"
    old.write_bytes(b"x" * 2048)
    recent.write_bytes(b"x" * 2048)
    removed = prune_old_backups(tmp_path, now)
    assert removed == [old]
    assert recent.exists()


def test_barometre_seuil_30():
    small = build_barometer({"FR": {"published": 3, "analysed": 10,
                                    "regions_total": 27, "regions_explored": 2}})
    assert small["sufficient_sample"] is False
    assert "Échantillon insuffisant" in small["mention"]
    big = build_barometer({"FR": {"published": 20, "analysed": 35,
                                  "regions_total": 27, "regions_explored": 27},
                           "DE": {"published": 5, "analysed": 5,
                                  "regions_total": 38, "regions_explored": 10}})
    assert big["sufficient_sample"] is True
    assert SOURCE_MENTION in barometer_to_csv(big)
    assert SOURCE_MENTION in barometer_to_svg(big)
    assert "ne décrivent pas toutes les fermes d'Europe" in SOURCE_MENTION
    assert MIN_BACKUP_BYTES > 0


def test_rapport_dominical_sans_donnee_ferme():
    from automation.community.weekly_analyst import build_weekly_report
    report = build_weekly_report(counts={"published": 2, "reviews_pending": 1})
    for section in ("À décider", "Cette semaine", "Santé", "Test des services",
                    "Demandes des visiteurs", "Dictionnaire", "Observatoire"):
        assert section in report
    assert "@" not in report  # aucun e-mail, aucun nom de ferme
