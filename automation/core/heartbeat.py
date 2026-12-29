"""Signal « vivant » vers l'alarme extérieure — aucune donnée de ferme (04 §16)."""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)


def send_heartbeat(url: str | None, *, dry_run: bool = False, transport=None) -> bool:
    """GET simple sur HEARTBEAT_URL. Sans URL ou en dry-run : n'envoie rien."""
    if dry_run or not url:
        log.info("heartbeat id=0 dry_run=%s configured=%s", dry_run, bool(url))
        return False
    import httpx

    try:
        with httpx.Client(timeout=10, transport=transport) as client:
            resp = client.get(url)
            ok = resp.status_code < 400
            log.info("heartbeat id=0 status=%s", resp.status_code)
            return ok
    except Exception:  # l'alarme ne doit jamais faire échouer le robot
        log.warning("heartbeat id=0 erreur réseau")
        return False
