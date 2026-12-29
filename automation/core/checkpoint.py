"""Points de reprise par robot (worker_state.checkpoint) — reprise sans doublon."""
from __future__ import annotations

import json


class CheckpointStore:
    """Lit/écrit le checkpoint JSON d'un robot. Adaptateur base ou mémoire."""

    def __init__(self, db=None, robot: str = ""):
        self.db = db
        self.robot = robot
        self.memory: dict = {}

    def load(self) -> dict:
        if self.db is None:
            return dict(self.memory)
        row = self.db.fetchone(
            "select checkpoint from public.worker_state where robot = %s", (self.robot,)
        )
        if not row:
            return {}
        cp = row.get("checkpoint") or {}
        return json.loads(cp) if isinstance(cp, str) else dict(cp)

    def save(self, checkpoint: dict) -> None:
        self.memory = dict(checkpoint)
        if self.db is not None:
            self.db.execute(
                "update public.worker_state set checkpoint = %s::jsonb, last_run_at = now() where robot = %s",
                (json.dumps(checkpoint), self.robot),
            )

    def mark_done(self, key: str) -> dict:
        """Marque un élément comme traité (clé stable, ex. identifiant numérique)."""
        cp = self.load()
        done = list(cp.get("done", []))
        if key not in done:
            done.append(key)
        cp["done"] = done[-5000:]  # borne mémoire raisonnable
        self.save(cp)
        return cp

    def is_done(self, key: str) -> bool:
        return key in self.load().get("done", [])
