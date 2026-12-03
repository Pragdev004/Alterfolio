"""Feature 017 step 4: paced valuation and price freshness."""

from datetime import datetime, timedelta, timezone

import pytest

from app.domain.display import freshness_text, pacing_text
from app.domain.pacing import MarketState, pace
from app.domain.timezones import IST
from app.domain.instrument import Instrument
from app.domain.enums import Exchange
from tests.conftest import USER_A  # noqa: F401
from tests.test_api import BUY, as_user, body  # noqa: F401
from tests.test_api_summary import NOW, RELIANCE, TCS_ISIN, FakeMarket, app, client, market, q, summary  # noqa: F401


def ist(y, m, d, hh, mm, ss=0):
    return datetime(y, m, d, hh, mm, ss, tzinfo=IST)


# 2026-03-02 is a Monday.
@pytest.mark.parametrize("when, state", [
    (ist(2026, 3, 2, 9, 14, 59), MarketState.CLOSED), (ist(2026, 3, 2, 9, 15), MarketState.OPEN),
    (ist(2026, 3, 2, 12, 0), MarketState.OPEN), (ist(2026, 3, 2, 15, 29, 59), MarketState.OPEN),
    (ist(2026, 3, 2, 15, 30), MarketState.CLOSED), (ist(2026, 3, 7, 11, 0), MarketState.CLOSED),  # Saturday
    (ist(2026, 3, 8, 11, 0), MarketState.CLOSED),  # Sunday
])
def test_market_state_by_ist_clock_time(when, state):
    assert pace(when).market_state is state


def test_open_is_a_steady_minute_and_never_per_second():
    p = pace(ist(2026, 3, 2, 11, 0, 7))
    assert (p.market_state, p.refresh_after_seconds, p.next_open) == (MarketState.OPEN, 60, None)


def test_closed_is_calm_capped_at_an_hour_and_sooner_only_when_the_open_is_near():
    assert pace(ist(2026, 3, 2, 18, 0)).refresh_after_seconds == 3600  # overnight: not every minute
    assert pace(ist(2026, 3, 2, 9, 10)).refresh_after_seconds == 300  # five minutes before the open
    assert pace(ist(2026, 3, 2, 9, 14, 30)).refresh_after_seconds == 60  # floor: never faster than a minute


def test_the_next_open_skips_the_weekend_and_is_an_aware_ist_instant():
    friday_evening = pace(ist(2026, 3, 6, 18, 0))
    assert friday_evening.next_open == ist(2026, 3, 9, 9, 15)  # Monday
    assert pace(ist(2026, 3, 7, 11, 0)).next_open == ist(2026, 3, 9, 9, 15)  # Saturday
    assert pace(ist(2026, 3, 2, 8, 0)).next_open == ist(2026, 3, 2, 9, 15)  # same day, before the open
    assert pace(ist(2026, 3, 2, 8, 0)).next_open.tzinfo is not None


def test_a_naive_instant_is_refused():
    with pytest.raises(ValueError):
        pace(datetime(2026, 3, 2, 10, 0))


def test_pace_accepts_any_timezone_for_the_same_instant():
    assert pace(datetime(2026, 3, 2, 4, 0, tzinfo=timezone.utc)) == pace(ist(2026, 3, 2, 9, 30))


def test_pacing_wording_says_holidays_are_not_modelled():
    assert "once a minute" in pacing_text("OPEN", None)
    closed = pacing_text("CLOSED", ist(2026, 3, 9, 9, 15))
    assert "9 Mar 2026, 09:15 IST" in closed and "holidays are not modelled" in closed


# ---- through the route -----------------------------------------------------------------------------------------------------

def test_a_current_valuation_says_where_and_when_the_prices_came_from(client, market):
    client.post("/trades", json=body())
    market.outcomes[RELIANCE] = q(RELIANCE, "120.5")
    f = summary(client).json()["freshness"]
    assert f["flag"] == "CURRENT" and f["sources"] == ["fake"] and f["stale_count"] == 0 and f["missing_count"] == 0
    assert f["newest_price_at_display"] == f["oldest_price_at_display"] == "2 Mar 2026, 14:30 IST"
    assert f["text"] == "Prices from fake, as of 2 Mar 2026, 14:30 IST."


def test_a_stale_price_is_flagged_and_not_used(client, market):
    client.post("/trades", json=body())
    market.outcomes[RELIANCE] = q(RELIANCE, "120.5", age=timedelta(days=30))
    f = summary(client).json()["freshness"]
    assert f["flag"] == "STALE" and f["stale_count"] == 1 and f["newest_price_at"] is None
    assert "older than the allowed age" in f["text"]


def test_no_quote_at_all_is_unavailable(client, market):
    client.post("/trades", json=body())
    f = summary(client).json()["freshness"]
    assert f["flag"] == "UNAVAILABLE" and f["missing_count"] == 1 and f["text"] == "No price could be fetched, so nothing is valued."


def test_one_priced_and_one_not_is_partial_with_the_counts(client, market):
    client.post("/trades", json=body())
    client.post("/trades", json=body(symbol="TCS", isin=TCS_ISIN, name="Tata Consultancy"))
    market.outcomes[RELIANCE] = q(RELIANCE, "120.5")
    f = summary(client).json()["freshness"]
    assert f["flag"] == "PARTIAL" and f["missing_count"] == 1
    assert f["text"].startswith("1 of 2 holdings has no current price and is not valued.")


def test_the_summary_carries_the_pacing_hint(client, market):
    p = summary(client).json()["pacing"]
    assert p["market_state"] == "CLOSED" and p["refresh_after_seconds"] == 3600 and p["holidays_modelled"] is False
    assert p["next_open"] == "2026-03-03T03:45:00Z" and p["next_open_display"] == "3 Mar 2026, 09:15 IST"


def test_freshness_text_for_a_span_of_prices():
    a, b = ist(2026, 3, 2, 14, 0), ist(2026, 3, 2, 14, 30)
    assert freshness_text("CURRENT", 2, 0, 0, ["Yahoo Finance"], b, a) == \
        "Prices from Yahoo Finance, as of between 2 Mar 2026, 14:00 IST and 2 Mar 2026, 14:30 IST."
