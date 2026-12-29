"""Verrou global consultatif : un seul robot écrit à la fois (04 §1.1).

45 minutes, 3 essais espacés de 5 minutes (paramétrables en test).
"""
from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Callable, Iterator


class LockUnavailable(Exception):
    pass


class GlobalLock:
    def __init__(
        self,
        acquire_fn: Callable[[], bool],
        release_fn: Callable[[], None] | None = None,
        *,
        attempts: int = 3,
        delay_seconds: float = 300.0,
        sleep_fn: Callable[[float], None] = time.sleep,
    ):
        self._acquire = acquire_fn
        self._release = release_fn
        self.attempts = attempts
        self.delay_seconds = delay_seconds
        self._sleep = sleep_fn
        self.acquired = False

    def acquire(self) -> bool:
        for i in range(self.attempts):
            if self._acquire():
                self.acquired = True
                return True
            if i < self.attempts - 1:
                self._sleep(self.delay_seconds)
        return False

    def release(self) -> None:
        if self.acquired and self._release is not None:
            self._release()
        self.acquired = False


class InMemoryAdvisoryLock:
    """Verrou consultatif simulé (tests : deux robots, un seul écrit)."""

    def __init__(self):
        self.holder: str | None = None

    def try_acquire(self, name: str) -> bool:
        if self.holder is None:
            self.holder = name
            return True
        return False

    def release(self, name: str) -> None:
        if self.holder == name:
            self.holder = None


def db_lock(db, robot: str, *, attempts: int = 3, delay_seconds: float = 300.0,
            sleep_fn: Callable[[float], None] = time.sleep) -> GlobalLock:
    """Verrou via worker_state.locked_until (45 min) + verrou consultatif de session."""

    def acquire() -> bool:
        row = db.fetchone(
            "select 1 from public.worker_state where locked_until > now() and robot <> %s limit 1",
            (robot,),
        )
        if row:
            return False
        db.execute(
            "update public.worker_state set locked_until = now() + interval '45 minutes' "
            "where robot = %s",
            (robot,),
        )
        return True

    def release() -> None:
        db.execute(
            "update public.worker_state set locked_until = null where robot = %s", (robot,)
        )

    return GlobalLock(acquire, release, attempts=attempts, delay_seconds=delay_seconds,
                      sleep_fn=sleep_fn)


@contextmanager
def robot_lock(lock: GlobalLock) -> Iterator[bool]:
    """Acquiert le verrou ; False = un autre robot tourne, sortir sans erreur."""
    got = lock.acquire()
    try:
        yield got
    finally:
        if got:
            lock.release()
