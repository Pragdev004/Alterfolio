"""Feature 019: in-memory snapshots for the prompt-pack bridge. Process memory only; scoped to the user; expire; capped.

A snapshot holds exactly what the pack showed (facts, shown passages, as-of day), so a pasted answer is checked against the same
numbers the prompt carried, never against a fresh computation.
"""

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from app.analyst.types import Fact, Passage

TTL = timedelta(minutes=30)
MAX_PER_USER = 20
MAX_TOTAL = 200


@dataclass(frozen=True)
class Snapshot:
    user_id: UUID
    created: datetime
    as_of: object  # datetime.date
    facts: tuple[Fact, ...]
    passages: tuple[Passage, ...]  # in the order shown as D1, D2, ...
    intents: tuple[str, ...]


class PackStore:
    def __init__(self) -> None:
        self._items: dict[str, Snapshot] = {}

    def _prune(self, now: datetime) -> None:
        for key in [k for k, s in self._items.items() if now - s.created > TTL]:
            del self._items[key]

    def put(self, snap: Snapshot, now: datetime) -> str:
        self._prune(now)
        mine = sorted((k for k, s in self._items.items() if s.user_id == snap.user_id), key=lambda k: self._items[k].created)
        for key in mine[: max(0, len(mine) - MAX_PER_USER + 1)]:
            del self._items[key]
        while len(self._items) >= MAX_TOTAL:
            del self._items[min(self._items, key=lambda k: self._items[k].created)]
        pack_id = secrets.token_urlsafe(16)
        self._items[pack_id] = snap
        return pack_id

    def get(self, pack_id: str, user_id: UUID, now: datetime) -> Snapshot | None:
        """None for an unknown, expired or another user's pack; the three look the same to the caller."""
        self._prune(now)
        snap = self._items.get(pack_id)
        return snap if snap is not None and snap.user_id == user_id else None
