"""Accès PostgreSQL (psycopg, rôle egp_robot) — couche mockable pour les tests.

Les robots ne manipulent que des identifiants numériques dans les journaux (R14).
"""
from __future__ import annotations

import hashlib
import hmac
from typing import Any, Protocol


class DatabaseProtocol(Protocol):
    def fetchall(self, sql: str, params: tuple = ()) -> list[dict]: ...
    def fetchone(self, sql: str, params: tuple = ()) -> dict | None: ...
    def execute(self, sql: str, params: tuple = ()) -> int: ...
    def scalar(self, sql: str, params: tuple = ()) -> Any: ...


def hash_value(value: str, pepper: str | None = None) -> str:
    """HMAC-SHA-256 d'une adresse e-mail normalisée (03 §6.3). Sans poivre en test sec."""
    normalized = value.strip().lower()
    key = (pepper or "").encode()
    return hmac.new(key, normalized.encode(), hashlib.sha256).hexdigest()


class Database:
    """Petite enveloppe psycopg3 : une connexion, transactions explicites."""

    def __init__(self, url: str):
        import psycopg  # import paresseux : les tests unitaires n'ont pas de base

        self._conn = psycopg.connect(url, connect_timeout=20)
        self._conn.autocommit = False

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "Database":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def _rows(self, cur) -> list[dict]:
        cols = [d.name for d in cur.description] if cur.description else []
        return [dict(zip(cols, row)) for row in cur.fetchall()]

    def fetchall(self, sql: str, params: tuple = ()) -> list[dict]:
        with self._conn.cursor() as cur:
            cur.execute(sql, params)
            rows = self._rows(cur)
        self._conn.commit()
        return rows

    def fetchone(self, sql: str, params: tuple = ()) -> dict | None:
        rows = self.fetchall(sql, params)
        return rows[0] if rows else None

    def scalar(self, sql: str, params: tuple = ()) -> Any:
        row = self.fetchone(sql, params)
        return next(iter(row.values())) if row else None

    def execute(self, sql: str, params: tuple = ()) -> int:
        with self._conn.cursor() as cur:
            cur.execute(sql, params)
            count = cur.rowcount
        self._conn.commit()
        return count

    def set_actor(self, actor: str, source: str = "") -> None:
        """Réglage transactionnel egp.actor lu par les triggers SQL (R18)."""
        with self._conn.cursor() as cur:
            cur.execute("select set_config('egp.actor', %s, true)", (actor,))
            cur.execute("select set_config('egp.source', %s, true)", (source,))
        self._conn.commit()


def connect(url: str | None) -> Database:
    if not url:
        raise RuntimeError("DATABASE_URL_ROBOT manquant")
    return Database(url)


class InMemoryDatabase:
    """Base factice pour tests : enregistre les requêtes, répond par files préparées."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple]] = []
        self._fetchall_queue: list[list[dict]] = []
        self._fetchone_queue: list[dict | None] = []
        self._scalar_queue: list[Any] = []
        self._execute_results: list[int] = []

    def queue_fetchall(self, rows: list[dict]) -> None:
        self._fetchall_queue.append(rows)

    def queue_fetchone(self, row: dict | None) -> None:
        self._fetchone_queue.append(row)

    def queue_scalar(self, value: Any) -> None:
        self._scalar_queue.append(value)

    def queue_execute(self, count: int = 1) -> None:
        self._execute_results.append(count)

    def fetchall(self, sql: str, params: tuple = ()) -> list[dict]:
        self.calls.append((sql, params))
        return self._fetchall_queue.pop(0) if self._fetchall_queue else []

    def fetchone(self, sql: str, params: tuple = ()) -> dict | None:
        self.calls.append((sql, params))
        return self._fetchone_queue.pop(0) if self._fetchone_queue else None

    def scalar(self, sql: str, params: tuple = ()) -> Any:
        self.calls.append((sql, params))
        return self._scalar_queue.pop(0) if self._scalar_queue else None

    def execute(self, sql: str, params: tuple = ()) -> int:
        self.calls.append((sql, params))
        return self._execute_results.pop(0) if self._execute_results else 1

    def set_actor(self, actor: str, source: str = "") -> None:
        self.calls.append((f"set_actor:{actor}:{source}", ()))
