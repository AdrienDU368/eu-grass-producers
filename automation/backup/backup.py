"""Sauvegarde hebdomadaire chiffrée (03 §9, 04 §12) — robot BACKUP.

pg_dump via DATABASE_URL_OWNER_DIRECT -> chiffrement gpg (repli age) avec
BACKUP_PASSPHRASE -> dépôt privé en release -> rétention 8 semaines.
Fichier vide ou anormalement petit = échec signalé.

CLI : python -m automation.backup.backup [--dry-run] [--dir DIR]
"""
from __future__ import annotations

import argparse
import logging
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

log = logging.getLogger("backup")

MIN_BACKUP_BYTES = 1024
RETENTION = timedelta(weeks=8)


class BackupFailed(Exception):
    pass


def default_runner(command: list[str], *, env: dict | None = None) -> int:
    return subprocess.run(command, env={**os.environ, **(env or {})},
                          check=False).returncode


def pg_dump(plain_path: Path, database_url: str, *, runner=default_runner) -> None:
    rc = runner(["pg_dump", "--format=custom", "--no-owner", "-f", str(plain_path),
                 database_url])
    if rc != 0:
        raise BackupFailed("pg_dump a échoué")


def encrypt_file(plain_path: Path, encrypted_path: Path, passphrase: str,
                 *, runner=default_runner, which=shutil.which) -> str:
    """Chiffre avec gpg si disponible, sinon age. Renvoie l'outil utilisé."""
    if which("gpg"):
        rc = runner(
            ["gpg", "--batch", "--yes", "--pinentry-mode", "loopback",
             "--passphrase-env", "BACKUP_PASSPHRASE", "--symmetric",
             "--cipher-algo", "AES256", "-o", str(encrypted_path), str(plain_path)],
            env={"BACKUP_PASSPHRASE": passphrase})
        if rc != 0:
            raise BackupFailed("chiffrement gpg a échoué")
        return "gpg"
    if which("age"):
        rc = runner(["age", "--passphrase", "-o", str(encrypted_path), str(plain_path)],
                    env={"AGE_PASSPHRASE": passphrase})
        if rc != 0:
            raise BackupFailed("chiffrement age a échoué")
        return "age"
    raise BackupFailed("ni gpg ni age disponible pour chiffrer la sauvegarde")


def check_backup_file(path: Path, *, min_bytes: int = MIN_BACKUP_BYTES) -> int:
    """Garde-fou : fichier vide ou anormalement petit = échec."""
    size = path.stat().st_size if path.exists() else 0
    if size < min_bytes:
        raise BackupFailed(f"sauvegarde vide ou trop petite ({size} octets)")
    return size


def prune_old_backups(directory: Path, now: datetime, *,
                      retention: timedelta = RETENTION) -> list[Path]:
    """Supprime les sauvegardes de plus de 8 semaines."""
    removed = []
    if not directory.exists():
        return removed
    for path in directory.glob("egp-*.dump.*"):
        try:
            stamp = datetime.strptime(path.name.split("-")[1][:8], "%Y%m%d")
        except (ValueError, IndexError):
            continue
        age = now.replace(tzinfo=None) - stamp
        if age > retention:
            path.unlink()
            removed.append(path)
    return removed


def run_backup(*, database_url: str | None, passphrase: str | None, directory: Path,
               dry_run: bool = False, runner=default_runner, which=shutil.which,
               now: datetime | None = None, min_bytes: int = MIN_BACKUP_BYTES) -> dict:
    now = now or datetime.now(timezone.utc)
    stamp = now.strftime("%Y%m%d")
    plain = directory / f"egp-{stamp}.dump"
    encrypted = directory / f"egp-{stamp}.dump.gpg"
    if dry_run:
        log.info("BACKUP dry-run : pg_dump et chiffrement simulés, rien écrit")
        return {"dry_run": True, "file": encrypted.name}
    if not database_url:
        raise BackupFailed("DATABASE_URL_OWNER_DIRECT manquant")
    if not passphrase:
        raise BackupFailed("BACKUP_PASSPHRASE manquant")
    directory.mkdir(parents=True, exist_ok=True)
    try:
        pg_dump(plain, database_url, runner=runner)
        check_backup_file(plain, min_bytes=min_bytes)
        tool = encrypt_file(plain, encrypted, passphrase, runner=runner, which=which)
        size = check_backup_file(encrypted, min_bytes=min_bytes)
    finally:
        if plain.exists():
            plain.unlink()  # le clair ne reste jamais sur le disque
    removed = prune_old_backups(directory, now)
    log.info("BACKUP terminé : %s (%s octets, %s), %s ancienne(s) supprimée(s)",
             encrypted.name, size, tool, len(removed))
    return {"file": encrypted.name, "bytes": size, "tool": tool,
            "pruned": len(removed)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="BACKUP")
    parser.add_argument("--dry-run", action="store_true",
                        help="ne lance ni pg_dump ni chiffrement")
    parser.add_argument("--dir", default="backups")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    from automation.core.settings import Settings

    settings = Settings.from_env()
    try:
        result = run_backup(database_url=settings.database_url_owner_direct,
                            passphrase=settings.backup_passphrase,
                            directory=Path(args.dir), dry_run=args.dry_run)
        log.info("BACKUP %s", result)
    except BackupFailed as exc:
        log.error("BACKUP échec : %s", exc)
        return 1
    from automation.core.heartbeat import send_heartbeat

    send_heartbeat(settings.heartbeat_url, dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
