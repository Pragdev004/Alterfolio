"""Feature 018 step 3: GET /overview. A missing part makes a total Unavailable with a reason, never a silent 0."""

from tests.conftest import USER_B
from tests.test_api import as_user, body
from tests.test_api_imports import post_csv
from tests.test_api_summary import RELIANCE, TCS_ISIN, app, client, market, q  # noqa: F401  (fixtures and helpers)
from tests.test_tradebook_import import csv_bytes, r


def ov(client):
    resp = client.get("/overview")
    assert resp.status_code == 200
    return resp.json()


def test_the_overview_tells_the_client_how_long_to_wait_before_asking_again(client, market):
    seconds = ov(client)["refresh_after_seconds"]
    assert isinstance(seconds, int) and 60 <= seconds <= 3600  # the server's pacing, the same rule as /portfolio/summary


def profile_and_source(client, kind, name, amount=None, as_of="2026-02-20"):
    p = client.post("/sources/profiles", json={"label": "Me"}).json()
    s = client.post("/sources", json={"profile_id": p["id"], "kind": kind, "name": name}).json()
    if amount is not None:
        client.post(f"/sources/{s['id']}/balances", json={"as_of": as_of, "amount": amount})
    return s


def test_an_empty_ledger_is_zero_assets_and_unavailable_liabilities_and_net_worth(client, market):
    o = ov(client)
    assert o["status"] == "COMPLETE" and o["total_assets_display"] == "₹0.00"
    assert o["liabilities"] is None and o["liabilities_display"] == "Unavailable" and "Add one under Sources" in o["liabilities_unavailable_reason"]
    assert o["net_worth_display"] == "Unavailable" and "every liability entered" in o["net_worth_unavailable_reason"]
    assert (o["credits_display"], o["debits_display"], o["net_cashflow_display"]) == ("₹0.00", "₹0.00", "₹0.00")
    assert any("Transfers between accounts are not modelled" in n for n in o["notes"])


def test_assets_are_holdings_at_the_latest_price_plus_typed_balances(client, market):
    client.post("/trades", json=body())
    market.outcomes[RELIANCE] = q(RELIANCE, "120")
    profile_and_source(client, "BANK", "Savings", "5000")
    o = ov(client)
    assert (o["holdings_value"], o["typed_assets"], o["total_assets"]) == ("1200.000000", "5000.000000", "6200.000000")
    assert o["total_assets_display"] == "₹6,200.00" and o["net_worth"] is None  # liabilities not entered yet


def test_net_worth_needs_every_part_and_is_assets_minus_liabilities(client, market):
    client.post("/trades", json=body())
    market.outcomes[RELIANCE] = q(RELIANCE, "120")
    profile_and_source(client, "LOAN", "Home loan", "400")
    o = ov(client)
    assert o["liabilities"] == "400.000000" and o["net_worth"] == "800.000000" and o["net_worth_display"] == "₹800.00"


def test_a_loan_source_without_a_balance_never_shows_zero(client, market):
    client.post("/trades", json=body())
    market.outcomes[RELIANCE] = q(RELIANCE, "120")
    profile_and_source(client, "LOAN", "Home loan")  # registered, no balance typed
    o = ov(client)
    assert o["liabilities"] is None and "no balance entered" in o["liabilities_unavailable_reason"] and o["net_worth"] is None


def test_a_partly_priced_portfolio_has_no_net_worth_and_says_why(client, market):
    client.post("/trades", json=body())
    client.post("/trades", json=body(symbol="TCS", isin=TCS_ISIN, name="Tata Consultancy"))
    market.outcomes[RELIANCE] = q(RELIANCE, "120")
    profile_and_source(client, "LOAN", "Loan", "100")
    o = ov(client)
    assert o["status"] == "PARTIAL" and o["net_worth"] is None and o["valued_holdings_count"] == 1
    assert o["total_assets"] == "1200.000000"  # the priced part only, labelled partial by `status`


def test_no_prices_at_all_makes_total_assets_unavailable(client, market):
    client.post("/trades", json=body())
    o = ov(client)
    assert o["status"] == "UNAVAILABLE" and o["total_assets_display"] == "Unavailable"
    assert "No holding could be priced" in o["total_assets_unavailable_reason"]


def test_realized_pnl_and_trading_cashflow_come_from_the_ledger(client, market):
    client.post("/trades", json=body())
    client.post("/trades", json=body(side="SELL", quantity="4", price_per_unit="120", trade_timestamp="2026-01-02T10:00:00Z"))
    market.outcomes[RELIANCE] = q(RELIANCE, "130")
    o = ov(client)
    assert o["realized_gross"] == "80.000000" and o["realized_net"] == "80.000000"  # typed trades carry their own charges
    assert (o["credits"], o["debits"], o["net_cashflow"]) == ("480.000000", "1000.000000", "-520.000000")
    assert o["net_cashflow_display"].startswith("−")  # a true minus sign


def test_an_unmatched_sell_makes_realized_unavailable_with_the_reason(client, market):
    post_csv(client, csv_bytes(r(1, side="sell", qty="5", price="100", ts="2026-01-02T09:30:00")))
    o = ov(client)
    assert o["realized_gross_display"] == "Unavailable" and "no earlier buy" in o["realized_gross_unavailable_reason"]


def test_without_rates_net_of_charges_is_unavailable_but_gross_is_shown(client, market):
    post_csv(client, csv_bytes(r(1, qty="10", price="100", ts="2026-01-02T09:30:00"), r(2, side="sell", qty="4", price="120", ts="2026-01-03T09:30:00")))
    o = ov(client)
    assert o["realized_gross"] == "80.000000" and o["realized_net"] is None and "No statutory rates" in o["realized_net_unavailable_reason"]
    assert o["charges_confidence_text"] == "No rates file is configured."


def test_a_stale_typed_source_is_counted_and_balances_are_user_scoped(client, market, app):
    from datetime import timedelta
    from tests.test_api_summary import NOW
    profile_and_source(client, "BANK", "Savings", "5000")
    app.state.clock = lambda: NOW + timedelta(days=60)
    assert ov(client)["stale_sources"] == 1
    as_user(app, USER_B)
    o = ov(client)
    assert o["typed_assets"] is None and o["stale_sources"] == 0
