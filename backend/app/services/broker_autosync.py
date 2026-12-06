"""Feature 033: keep the ledger current while a broker login is live. A deterministic job, not an AI agent.

While the market is open it syncs every authorised (user, broker) once a minute, using the same service and the same dedupe as the
Sync button, so repeating is safe. A lapsed login stops for that login only (the service already drops it and the reconnect banner
shows); a rate limit cools that login for a few minutes; any other failure is skipped. Nothing here logs a key, token or response.
It needs a running process and a login made that morning: tokens live in memory.
"""

import logging
from collections.abc import Callable
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy.orm import Session

from app.domain.pacing import MarketState, pace
from app.providers.broker.port import RATE_LIMITED
from app.services.broker_sessions import BrokerSessions
from app.services.broker_sync import BrokerSyncError, BrokerSyncService

log = logging.getLogger(__name__)
COOL_DOWN = timedelta(minutes=5)


class BrokerAutoSync:
    def __init__(
        self,
        store: BrokerSessions,
        session_factory: Callable[[], Session],
        build_service: Callable[[Session], BrokerSyncService],
        clock: Callable[[], datetime],
    ) -> None:
        self._store = store
        self._session_factory = session_factory
        self._build = build_service
        self._clock = clock
        self._cool_until: dict[tuple[UUID, str], datetime] = {}

    def run_once(self) -> int:
        """One pass. Returns how many logins were synced. Does nothing while the market is closed."""
        now = self._clock()
        if pace(now).market_state is not MarketState.OPEN:
            return 0
        done = 0
        for user_id, code in self._store.active():
            if self._cool_until.get((user_id, code), now) > now:
                continue
            try:
                with self._session_factory() as session:
                    self._build(session).sync(user_id=user_id, code=code)
                done += 1
            except BrokerSyncError as e:
                if e.code == RATE_LIMITED:
                    self._cool_until[(user_id, code)] = now + COOL_DOWN
                # token_expired: the service already dropped the login; anything else is tried again next pass
            except Exception:  # a bad pass must never stop the job; no detail is logged (it could hold broker text)
                log.warning("broker auto-sync pass failed for %s", code)
        return done
