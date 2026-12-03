"""Feature 021: the as-of closing price the earnings-yield check needs, from the daily-bar port (the same path the analyses use).

Used only when a verified benchmark is configured (otherwise the check is UNAVAILABLE whatever the price). A failed lookup is None,
never an estimate. The close is the provider-reported close of the last session on or before the as-of day."""

from collections.abc import Callable
from datetime import date, datetime, timedelta
from decimal import Decimal

from app.domain.enums import Exchange
from app.domain.instrument import Instrument
from app.services.market_series import MarketSeriesService, ResolvedSeries


def close_on_or_before(provider, clock: Callable[[], datetime]) -> Callable[[str, date], Decimal | None]:
    def price_for(symbol: str, as_of: date) -> Decimal | None:
        service = MarketSeriesService(provider=provider, clock=clock)
        resolved = service.resolve_series([Instrument(symbol, Exchange.NSE)], as_of - timedelta(days=14), as_of)
        if not isinstance(resolved, ResolvedSeries):
            return None
        bars = [b for b in resolved.series.bars if b.session_date <= as_of]
        return max(bars, key=lambda b: b.session_date).close if bars else None

    return price_for
