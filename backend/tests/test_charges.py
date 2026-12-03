"""Feature 017 step 3: gross versus net-of-charges, the service report and GET /portfolio/charges."""

from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal as D
from pathlib import Path
from uuid import uuid4

import pytest

from app.domain.enums import Exchange, TradeSide
from app.domain.instrument import Instrument
from app.domain.statutory_charges import ChargeRates
from app.services.charges import estimate_charges
from app.services.charges_config import ChargesConfig, load_charges_config
from app.services.holdings import LedgerEntry
from tests.conftest import USER_B
from tests.test_api import app, as_user, client  # noqa: F401  (fixtures)
from tests.test_api_imports import post_csv
from tests.test_tradebook_import import ALPHA, BETA, csv_bytes, r

SHIPPED = Path(__file__).resolve().parents[1] / "config" / "statutory_charges.toml"
BASE = datetime(2025, 3, 3, 4, 0, tzinfo=timezone.utc)  # 09:30 IST
BUY, SELL = TradeSide.BUY, TradeSide.SELL
RATES = load_charges_config(SHIPPED).periods[0]
CFG = ChargesConfig((RATES,), None, "test")


def e(side, qty, price, minutes=0, *, isin=ALPHA, exchange=Exchange.NSE, provided=False, bid="1", day=0, fee="0", tax="0"):
    when = BASE + timedelta(days=day, minutes=minutes)
    return LedgerEntry(id=uuid4(), instrument=Instrument("S" + isin[-3:], exchange), side=side, quantity=D(qty), price_per_unit=D(price),
                       brokerage_fee=D(fee), taxes=D(tax), trade_timestamp=when, recorded_at=when, isin=isin, charges_provided=provided,
                       broker_trade_id=bid)


def test_a_buy_adds_its_charges_to_the_cost_and_a_sale_reduces_net_realized_pnl():
    rep = estimate_charges([e(BUY, 10, 100), e(SELL, 4, 120, 5, bid="2")], CFG)
    assert rep.status == "ESTIMATED" and rep.trades_estimated == 2 and rep.trades_without_rates == 0
    buy = D("1") + D("0.15") + D("0.0307") + D("0.001") + (D("0.0307") + D("0.001")) * D("0.18")  # turnover 1,000, hand-computed
    assert buy == D("1.187406")
    (h,) = rep.holdings
    assert h.invested_gross == D(600) and h.invested_net - h.invested_gross == buy * D("0.6")  # 6 of 10 shares remain
    (r_,) = rep.realized
    assert r_.realized_gross == D(80) and r_.realized_net < r_.realized_gross and r_.unmatched_quantity == D(0)
    assert rep.totals["total"] == sum(rep.totals[k] for k in ("stt", "stamp_duty", "exchange_txn", "sebi", "brokerage", "gst", "dp"))


def test_provided_charges_are_used_as_entered_and_nothing_is_estimated():
    rep = estimate_charges([e(BUY, 10, 100, provided=True, fee="5", tax="2")], CFG)
    assert rep.status == "NOT_NEEDED" and rep.trades_provided == 1 and rep.trades_estimated == 0 and rep.totals is None
    assert rep.holdings[0].invested_net == rep.holdings[0].invested_gross == D(1007)


def test_no_config_is_unavailable_never_a_guess():
    rep = estimate_charges([e(BUY, 10, 100)], None)
    assert rep.status == "UNAVAILABLE" and rep.totals is None and rep.trades_without_rates == 1
    assert rep.holdings[0].invested_net == rep.holdings[0].invested_gross


def test_a_trade_before_the_first_period_is_counted_and_left_uncharged_and_a_mix_is_partial():
    old = e(BUY, 10, 100, day=-2000)  # long before 2020-07-01
    assert estimate_charges([old], CFG).status == "UNAVAILABLE"
    mixed = estimate_charges([old, e(BUY, 5, 100, bid="9")], CFG)
    assert (mixed.status, mixed.trades_estimated, mixed.trades_without_rates) == ("PARTIAL", 1, 1)


def test_a_missing_exchange_rate_is_not_guessed():
    no_bse = ChargesConfig((replace(RATES, exchange_txn_pct=((Exchange.NSE, D("0.00297")),)),), None, "t")
    rep = estimate_charges([e(BUY, 1, 100, exchange=Exchange.BSE)], no_bse)
    assert rep.status == "UNAVAILABLE" and rep.trades_without_rates == 1


def test_dp_is_charged_once_per_isin_per_sell_day():
    dp = ChargesConfig((replace(RATES, dp_sell_per_isin_day=D("15.34")),), None, "t")
    buys = [e(BUY, 100, 10, bid="1"), e(BUY, 100, 10, isin=BETA, bid="2")]
    same_day = estimate_charges(buys + [e(SELL, 1, 10, 5, bid="3"), e(SELL, 1, 10, 6, bid="4")], dp)
    assert same_day.totals["dp"] == D("15.34")  # two sells, one ISIN, one day
    two_days = estimate_charges(buys + [e(SELL, 1, 10, 5, bid="3"), e(SELL, 1, 10, 5, bid="4", day=1)], dp)
    assert two_days.totals["dp"] == D("30.68")
    two_isins = estimate_charges(buys + [e(SELL, 1, 10, 5, bid="3"), e(SELL, 1, 10, 6, isin=BETA, bid="5")], dp)
    assert two_isins.totals["dp"] == D("30.68")


def test_an_unmatched_sell_has_no_realized_pnl_gross_or_net():
    rep = estimate_charges([e(SELL, 5, 100)], CFG)
    (r_,) = rep.realized
    assert r_.realized_gross is None and r_.realized_net is None and r_.unmatched_quantity == D(5)


def test_as_of_keeps_only_trades_at_or_before_it():
    entries = [e(BUY, 10, 100), e(SELL, 4, 120, bid="2", day=3)]
    early = estimate_charges(entries, CFG, as_of=BASE + timedelta(days=1))
    assert early.trades_estimated == 1 and early.realized == () and early.holdings[0].invested_gross == D(1000)
    assert estimate_charges(entries[:1], CFG) == early
    with pytest.raises(ValueError):
        estimate_charges(entries, CFG, as_of=datetime(2025, 3, 4))


# ---- the route -------------------------------------------------------------------------------------------------------------

@pytest.fixture
def configured(app):
    app.state.charges_config = load_charges_config(SHIPPED)
    return app


def test_the_route_reports_net_figures_with_server_displays_and_a_verified_label(configured, client):
    post_csv(client, csv_bytes(r(1, qty="10", price="100", ts="2025-03-03T09:30:00"), r(2, side="sell", qty="4", price="120", ts="2025-03-04T09:30:00")))
    out = client.get("/portfolio/charges").json()
    assert out["status"] == "ESTIMATED" and out["confidence"] == "VERIFIED_RATES" and out["rates_verified_on"] == "3 Dec 2026"
    assert "verified on 3 Dec 2026" in out["confidence_text"] and any("DP charge per ISIN per sell day is included" in a for a in out["assumptions"])
    assert (out["trades_estimated"], out["trades_provided"], out["trades_without_rates"]) == (2, 0, 0)
    t = out["totals"]
    assert t["total_display"].startswith("₹") and t["stt_display"].startswith("₹")
    (h,) = out["holdings"]
    assert h["invested_gross_display"] == "₹600.00" and h["invested_net"] is not None and h["charges_display"].startswith("₹")
    (re_,) = out["realized"]
    assert re_["realized_gross_display"] == "₹80.00" and re_["realized_net_display"].startswith("₹") and re_["note"] is None


def test_the_route_without_a_rates_file_is_unavailable_with_a_reason(client):
    post_csv(client, csv_bytes(r(1, qty="10", price="100", ts="2025-03-03T09:30:00")))
    out = client.get("/portfolio/charges").json()
    assert out["status"] == "UNAVAILABLE" and out["confidence"] is None and out["totals"] is None
    (h,) = out["holdings"]
    assert h["invested_net_display"] == "Unavailable" and h["invested_net_unavailable_reason"]


def test_the_route_is_user_scoped_and_point_in_time(configured, client, app):
    post_csv(client, csv_bytes(r(1, qty="10", price="100", ts="2025-03-02T09:30:00"),
                               r(2, side="sell", qty="4", price="120", ts="2025-03-09T09:30:00")))
    assert client.get("/portfolio/charges", params={"as_of": "2025-03-05T00:00:00+00:00"}).json()["realized"] == []
    assert len(client.get("/portfolio/charges", params={"as_of": "2025-03-10T00:00:00+00:00"}).json()["realized"]) == 1
    as_user(app, USER_B)
    other = client.get("/portfolio/charges").json()
    assert other["holdings"] == [] and other["realized"] == [] and other["totals"] is None


def test_the_route_rejects_a_naive_as_of(configured, client):
    assert client.get("/portfolio/charges", params={"as_of": "2025-03-05T00:00:00"}).status_code == 422
