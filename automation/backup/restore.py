"""Restauration d'une sauvegarde (essai trimestriel documenté, 03 §9).

Procédure sûre par défaut : --dry-run affiche les commandes sans rien exécuter.
Une vraie restauration exige --confirm et la phrase secrète hors dépôt.

CLI : python -m automation.backup.restore --file egp-YYYYMMDD.dump.gpg [--dry-run|--confirm]
"""
from __future__ import annotations

import argparse
import logging
import os
import subprocess
import sys
from pathlib import Path

log = logging.getLogger("restore")


def restore_commands(encrypted: Path, plain: Path, database_url: str,
                     tool: str = "gpg") -> list[list[str]]:
    if tool == "gpg":
        decrypt = ["gpg", "--batch", "--yes", "--pinentry-mode", "loopback",
                   "--passphrase-env", "BACKUP_PASSPHRASE", "-d", "-o", str(plain),
                   str(encrypted)]
    else:
        decrypt = ["age", "--decrypt", "-o", str(plain), str(encrypted)]
    restore = ["pg_restore", "--clean", "--if-exists", "--no-owner",
               "-d", database_url, str(plain)]
    return [decrypt, restore]


def run_restore(encrypted: Path, database_url: str | None, *, confirm: bool = False,
                dry_run: bool = True, runner=None, tmp_dir: Path | None = None) -> dict:
    """Dry-run par défaut : ne déchiffre ni ne restaure rien."""
    plain = (tmp_dir or Path(".")) / (encrypted.stem + ".plain")
    commands = restore_commands(encrypted, plain, database_url or "(URL non fournie)")
    if dry_run or not confirm:
        for cmd in commands:
            log.info("restauration (dry-run) : %s", " ".join(cmd[:2]) + " …")
        return {"dry_run": True, "commands": len(commands)}
    if not database_url:
        raise RuntimeError("DATABASE_URL_OWNER_DIRECT manquant")
    run = runner or (lambda c, env=None: subprocess.run(
        c, env={**os.environ, **(env or {})}, check=False).returncode)
    try:
        for cmd in commands:
            if run(cmd, env={"BACKUP_PASSPHRASE": os.environ.get("BACKUP_PASSPHRASE", "")}) != 0:
                raise RuntimeError("échec pendant la restauration")
    finally:
        if plain.exists():
            plain.unlink()
    log.info("restauration terminée")
    return {"dry_run": False, "commands": len(commands)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="restore")
    parser.add_argument("--file", required=True)
    parser.add_argument("--dry-run", action="store_true", default=True)
    parser.add_argument("--confirm", action="store_true",
                        help="exécute réellement la restauration")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    from automation.core.settings import Settings

    settings = Settings.from_env()
    result = run_restore(Path(args.file), settings.database_url_owner_direct,
                         confirm=args.confirm and not args.dry_run if args.confirm else False,
                         dry_run=not args.confirm)
    log.info("restore %s", result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
