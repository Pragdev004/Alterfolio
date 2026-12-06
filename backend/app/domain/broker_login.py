"""Feature 033: when a daily broker login stops working. Pure: stdlib + domain only; the caller passes the instant.

Some brokers (Zerodha's Kite Connect) end every login at a fixed hour each morning. The rule is stated from the broker's public
documentation and is NOT yet checked against a live account (plan 033, Phase 0), so the words that use it say "probably".
"""

from datetime import datetime, time, timedelta

from app.domain.timezones import IST

DAILY_RESET_AT = time(6, 0)  # IST


def _aware(value: datetime) -> bool:
    return value.tzinfo is not None and value.utcoffset() is not None


def daily_login_lapsed(authorised_at: datetime, now: datetime) -> bool:
    """True once the first 06:00 IST after the login was made has passed."""
    if not _aware(authorised_at) or not _aware(now):
        raise ValueError("both instants must be timezone-aware")
    local = authorised_at.astimezone(IST)
    boundary = datetime.combine(local.date(), DAILY_RESET_AT, tzinfo=IST)
    if local >= boundary:
        boundary += timedelta(days=1)
    return now >= boundary
