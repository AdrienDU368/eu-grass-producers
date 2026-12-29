"""Réglages lus depuis l'environnement uniquement (04 §15). Aucun secret en clair."""
from __future__ import annotations

import os
from dataclasses import dataclass


def _bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "oui"}


def _int(value: str | None, default: int) -> int:
    try:
        return int(value) if value not in (None, "") else default
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    database_url_robot: str | None = None
    database_url_owner_direct: str | None = None
    gemini_api_key: str | None = None
    groq_api_key: str | None = None
    openrouter_api_key: str | None = None
    bright_data_api_key: str | None = None
    exa_api_key: str | None = None
    tavily_api_key: str | None = None
    firecrawl_api_key: str | None = None
    smtp_host: str | None = None
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_port: int = 587
    imap_host: str | None = None
    imap_user: str | None = None
    imap_password: str | None = None
    imap_port: int = 993
    cloudflare_api_token: str | None = None
    cloudflare_account_id: str | None = None
    hash_pepper: str | None = None
    backup_passphrase: str | None = None
    backup_repo_token: str | None = None
    heartbeat_url: str | None = None
    admin_email: str | None = None
    site_url: str = "https://eu-grass-producers.example"
    allow_paid_fallbacks: bool = False
    openrouter_web_search_enabled: bool = False
    max_pages_per_farm: int = 5
    audit_batch_size: int = 10
    max_emails_per_day: int = 10
    max_verification_emails_per_day: int = 8
    gemini_model: str = "gemini-3.1-flash-lite"
    groq_model: str = "openai/gpt-oss-120b"
    openrouter_model: str = "openrouter/free"
    user_agent: str = "EUGrassProducersBot/1.0 (+https://eu-grass-producers.example/robot)"

    def __post_init__(self) -> None:
        # R11 : aucune bascule payante automatique, vérifiée au démarrage.
        if self.allow_paid_fallbacks:
            raise ValueError("ALLOW_PAID_FALLBACKS doit rester false (R11)")
        if self.openrouter_web_search_enabled:
            raise ValueError("OPENROUTER_WEB_SEARCH_ENABLED doit rester false (R11)")
        if int(os.environ.get("OPENROUTER_MAX_SEARCHES_PER_DAY", "0") or 0) > 0:
            raise ValueError("OPENROUTER_MAX_SEARCHES_PER_DAY doit rester 0 (R11)")

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "Settings":
        e = os.environ if env is None else env
        return cls(
            database_url_robot=e.get("DATABASE_URL_ROBOT") or None,
            database_url_owner_direct=e.get("DATABASE_URL_OWNER_DIRECT") or None,
            gemini_api_key=e.get("GEMINI_API_KEY") or None,
            groq_api_key=e.get("GROQ_API_KEY") or None,
            openrouter_api_key=e.get("OPENROUTER_API_KEY") or None,
            bright_data_api_key=e.get("BRIGHT_DATA_API_KEY") or None,
            exa_api_key=e.get("EXA_API_KEY") or None,
            tavily_api_key=e.get("TAVILY_API_KEY") or None,
            firecrawl_api_key=e.get("FIRECRAWL_API_KEY") or None,
            smtp_host=e.get("SMTP_HOST") or None,
            smtp_user=e.get("SMTP_USER") or None,
            smtp_password=e.get("SMTP_PASSWORD") or None,
            smtp_port=_int(e.get("SMTP_PORT"), 587),
            imap_host=e.get("IMAP_HOST") or None,
            imap_user=e.get("IMAP_USER") or None,
            imap_password=e.get("IMAP_PASSWORD") or None,
            imap_port=_int(e.get("IMAP_PORT"), 993),
            cloudflare_api_token=e.get("CLOUDFLARE_API_TOKEN") or None,
            cloudflare_account_id=e.get("CLOUDFLARE_ACCOUNT_ID") or None,
            hash_pepper=e.get("HASH_PEPPER") or None,
            backup_passphrase=e.get("BACKUP_PASSPHRASE") or None,
            backup_repo_token=e.get("BACKUP_REPO_TOKEN") or None,
            heartbeat_url=e.get("HEARTBEAT_URL") or None,
            admin_email=e.get("ADMIN_EMAIL") or None,
            site_url=e.get("SITE_URL") or "https://eu-grass-producers.example",
            allow_paid_fallbacks=_bool(e.get("ALLOW_PAID_FALLBACKS"), False),
            openrouter_web_search_enabled=_bool(e.get("OPENROUTER_WEB_SEARCH_ENABLED"), False),
            max_pages_per_farm=_int(e.get("MAX_PAGES_PER_FARM"), 5),
            audit_batch_size=_int(e.get("AUDIT_BATCH_SIZE"), 10),
            max_emails_per_day=_int(e.get("MAX_EMAILS_PER_DAY"), 10),
            max_verification_emails_per_day=_int(e.get("MAX_VERIFICATION_EMAILS_PER_DAY"), 8),
            gemini_model=e.get("GEMINI_MODEL") or "gemini-3.1-flash-lite",
            groq_model=e.get("GROQ_MODEL") or "openai/gpt-oss-120b",
            openrouter_model=e.get("OPENROUTER_MODEL") or "openrouter/free",
            user_agent=e.get("EGP_USER_AGENT")
            or "EUGrassProducersBot/1.0 (+https://eu-grass-producers.example/robot)",
        )
