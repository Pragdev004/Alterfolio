"""Feature 033: broker logins held in process memory only, per user and broker. Nothing here reaches the database or the disk.

Keys, secrets and tokens are cleared when the server restarts, which is also when a daily broker token would have lapsed
anyway. Reads and writes happen from the thread pool, so every access takes the lock.
"""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from threading import Lock
from uuid import UUID

from app.providers.broker.port import BrokerSession, Credentials

STATE_LIFETIME = timedelta(minutes=10)  # how long a started authorisation may take


@dataclass(frozen=True)
class SyncSummary:
    at: datetime
    imported: int
    duplicates: int
    rejected_total: int
    ignored: int


@dataclass(frozen=True)
class _Entry:
    creds: Credentials | None = None
    state: str | None = None
    state_at: datetime | None = None
    session: BrokerSession | None = None
    connected_at: datetime | None = None
    last_sync: SyncSummary | None = None
    lapsed_at: datetime | None = None  # a broker call said the login had ended; cleared by the next successful authorisation


class BrokerSessions:
    def __init__(self) -> None:
        self._lock = Lock()
        self._entries: dict[tuple[UUID, str], _Entry] = {}

    def _get(self, user_id: UUID, broker: str) -> _Entry:
        return self._entries.get((user_id, broker), _Entry())

    def _put(self, user_id: UUID, broker: str, **changes) -> None:
        self._entries[(user_id, broker)] = replace(self._get(user_id, broker), **changes)

    def begin(self, user_id: UUID, broker: str, creds: Credentials, state: str, at: datetime) -> None:
        with self._lock:
            self._put(user_id, broker, creds=creds, state=state, state_at=at, session=None, connected_at=None)

    def credentials(self, user_id: UUID, broker: str) -> Credentials | None:
        with self._lock:
            return self._get(user_id, broker).creds

    def pending_state(self, user_id: UUID, broker: str, now: datetime) -> str | None:
        """The state of an authorisation still inside its lifetime, else None."""
        with self._lock:
            e = self._get(user_id, broker)
            fresh = e.state is not None and e.state_at is not None and now - e.state_at <= STATE_LIFETIME
            return e.state if fresh else None

    def connect(self, user_id: UUID, broker: str, session: BrokerSession, at: datetime) -> None:
        with self._lock:
            self._put(user_id, broker, session=session, connected_at=at, state=None, state_at=None, lapsed_at=None)

    def session(self, user_id: UUID, broker: str) -> BrokerSession | None:
        with self._lock:
            return self._get(user_id, broker).session

    def connected_at(self, user_id: UUID, broker: str) -> datetime | None:
        with self._lock:
            return self._get(user_id, broker).connected_at

    def last_sync(self, user_id: UUID, broker: str) -> SyncSummary | None:
        with self._lock:
            return self._get(user_id, broker).last_sync

    def record_sync(self, user_id: UUID, broker: str, summary: SyncSummary) -> None:
        with self._lock:
            self._put(user_id, broker, last_sync=summary)

    def drop_session(self, user_id: UUID, broker: str, at: datetime) -> None:
        """The login lapsed: forget the token, keep the key and secret so authorising again is one step, and remember when."""
        with self._lock:
            self._put(user_id, broker, session=None, connected_at=None, lapsed_at=at)

    def lapsed_at(self, user_id: UUID, broker: str) -> datetime | None:
        with self._lock:
            return self._get(user_id, broker).lapsed_at

    def active(self) -> list[tuple[UUID, str]]:
        """Every (user, broker) that holds a login right now."""
        with self._lock:
            return [key for key, e in self._entries.items() if e.session is not None]

    def forget(self, user_id: UUID, broker: str) -> None:
        with self._lock:
            self._entries.pop((user_id, broker), None)
