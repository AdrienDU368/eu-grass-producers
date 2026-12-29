"""Quotas : consume_quota AVANT chaque appel, disjoncteur 80 % (R10, R11, R12).

Pause sans erreur : lever PausedQuota (code PAUSED_QUOTA), le robot sort proprement.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Callable

# Plafonds internes = 80 % des limites gratuites (miroir de quota_limits en SQL).
DEFAULT_LIMITS: dict[tuple[str, str, str], tuple[int | None, int]] = {
    ("GEMINI", "REQUESTS", "DAY"): (500, 400),
    ("GROQ", "REQUESTS", "DAY"): (1000, 800),
    ("GROQ", "TOKENS", "DAY"): (200000, 160000),
    ("OPENROUTER", "REQUESTS", "DAY"): (50, 40),
    ("BRIGHT_DATA", "CREDITS", "MONTH"): (5000, 4000),
    ("BRIGHT_DATA", "CREDITS", "DAY"): (None, 129),
    ("EXA", "SEARCHES", "MONTH"): (1400, 1120),
    ("EXA", "SEARCHES", "DAY"): (None, 36),
    ("TAVILY", "CREDITS", "MONTH"): (1000, 800),
    ("TAVILY", "CREDITS", "DAY"): (None, 25),
    ("FIRECRAWL", "PAGES", "MONTH"): (1000, 800),
    ("FIRECRAWL", "PAGES", "DAY"): (None, 25),
    ("MAILBOX", "EMAILS", "DAY"): (200, 10),
    ("NOMINATIM", "REQUESTS", "DAY"): (None, 20),
}


class PausedQuota(Exception):
    code = "PAUSED_QUOTA"

    def __init__(self, service: str, metric: str):
        super().__init__(f"PAUSED_QUOTA {service}/{metric}")
        self.service = service
        self.metric = metric


def validate_caps(limits: dict = DEFAULT_LIMITS) -> None:
    """Un plafond robot ne doit jamais dépasser 80 % de la limite gratuite (R12)."""
    for (service, metric, period), (free, cap) in limits.items():
        if cap < 0:
            raise ValueError(f"plafond négatif {service}/{metric}")
        if free is not None and cap > free * 0.8:
            raise ValueError(f"plafond > 80 % pour {service}/{metric}/{period}")


def _period_start(period: str, now: datetime):
    today = now.astimezone(timezone.utc).date()
    if period == "DAY":
        return today
    return today.replace(day=1)


class QuotaManager:
    """Deux modes : base réelle (fonction SQL consume_quota) ou compteur local."""

    def __init__(
        self,
        consume_fn: Callable[[str, str, int], bool] | None = None,
        block_fn: Callable[[str, datetime], None] | None = None,
        *,
        limits: dict = DEFAULT_LIMITS,
        now_fn: Callable[[], datetime] | None = None,
    ):
        validate_caps(limits)
        self._consume_fn = consume_fn
        self._block_fn = block_fn
        self._limits = limits
        self._now = now_fn or (lambda: datetime.now(timezone.utc))
        self.used: dict[tuple[str, str, str, object], int] = {}
        self.blocked_until: dict[str, datetime] = {}
        self.error_streak: dict[str, int] = {}

    # -- réservation -----------------------------------------------------
    def reserve(self, service: str, metric: str, amount: int = 1) -> bool:
        """À appeler AVANT tout appel externe. True = consommé, False = plafond."""
        if amount < 1:
            raise ValueError("montant de quota invalide")
        if self._consume_fn is not None:
            return bool(self._consume_fn(service, metric, amount))
        now = self._now()
        if self.blocked_until.get(service) and self.blocked_until[service] > now:
            return False
        rows = [(p, cap) for (s, m, p), (_f, cap) in self._limits.items() if s == service and m == metric]
        if not rows:
            raise KeyError(f"service/métrique inconnus: {service}/{metric}")
        for period, cap in rows:
            key = (service, metric, period, _period_start(period, now))
            if self.used.get(key, 0) + amount > cap:  # jamais au-dessus du plafond (R12)
                return False
        for period, _cap in rows:
            key = (service, metric, period, _period_start(period, now))
            self.used[key] = self.used.get(key, 0) + amount
        return True

    def ensure(self, service: str, metric: str, amount: int = 1) -> None:
        """Comme reserve, mais lève PausedQuota au lieu de renvoyer False."""
        if not self.reserve(service, metric, amount):
            raise PausedQuota(service, metric)

    # -- erreurs fournisseur ---------------------------------------------
    def record_rate_limit(self, service: str, retry_after: timedelta | None = None) -> datetime:
        """429 / quota dépassé : bloque le service jusqu'à remise à zéro ou délai fourni."""
        now = self._now()
        if retry_after is not None:
            until = now + retry_after
        else:
            # prochaine remise à zéro : minuit UTC (DAY) — borne prudente
            end = now.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
            until = end + timedelta(days=1)
        self.blocked_until[service] = until
        if self._block_fn is not None:
            self._block_fn(service, until)
        return until

    def record_error(self, service: str) -> bool:
        """3 erreurs de suite : pause du service pendant 6 heures (04 §13.2)."""
        self.error_streak[service] = self.error_streak.get(service, 0) + 1
        if self.error_streak[service] >= 3:
            until = self._now() + timedelta(hours=6)
            self.blocked_until[service] = until
            if self._block_fn is not None:
                self._block_fn(service, until)
            self.error_streak[service] = 0
            return True
        return False

    def record_success(self, service: str) -> None:
        self.error_streak[service] = 0


def quota_manager_for_db(db) -> QuotaManager:
    """QuotaManager branché sur public.consume_quota + api_quotas.blocked_until."""

    def consume(service: str, metric: str, amount: int) -> bool:
        return bool(db.scalar("select public.consume_quota(%s, %s, %s)", (service, metric, amount)))

    def block(service: str, until: datetime) -> None:
        db.execute(
            "update public.api_quotas set blocked_until = %s where service = %s and blocked_until is null",
            (until, service),
        )

    return QuotaManager(consume_fn=consume, block_fn=block)
