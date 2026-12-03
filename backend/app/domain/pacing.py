"""Paced valuation (Feature 017): when should a client look at prices again? Pure, stdlib + domain only; no clock (the caller
passes the instant). A steady cadence while the market is open, a calm one when it is closed, never a per-second tick.

Cash equity hours are Monday to Friday 09:15-15:30 IST. Exchange holidays and special sessions are NOT modelled: on a holiday
this reports OPEN during those hours and the quotes simply do not change.
"""

from dataclasses import dataclass
from datetime import datetime, time, timedelta
from enum import Enum

from app.domain.timezones import IST

OPEN_AT = time(9, 15)
CLOSE_AT = time(15, 30)
OPEN_REFRESH_SECONDS = 60
MIN_REFRESH_SECONDS = 60
MAX_CLOSED_REFRESH_SECONDS = 3600  # calm while closed: look again at most hourly, sooner only when the open is near


class MarketState(str, Enum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"


@dataclass(frozen=True)
class Pacing:
    market_state: MarketState
    refresh_after_seconds: int
    next_open: datetime | None  # aware IST instant; None while OPEN


def _open_on(local: datetime) -> datetime:
    return datetime.combine(local.date(), OPEN_AT, tzinfo=IST)


def pace(now: datetime) -> Pacing:
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    local = now.astimezone(IST)
    if local.weekday() < 5 and OPEN_AT <= local.time() < CLOSE_AT:
        return Pacing(MarketState.OPEN, OPEN_REFRESH_SECONDS, None)
    day = local
    if not (local.weekday() < 5 and local.time() < OPEN_AT):  # today's open has passed (or it is the weekend)
        day = local + timedelta(days=1)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    next_open = _open_on(day)
    wait = int((next_open - local).total_seconds())
    return Pacing(MarketState.CLOSED, max(MIN_REFRESH_SECONDS, min(MAX_CLOSED_REFRESH_SECONDS, wait)), next_open)
