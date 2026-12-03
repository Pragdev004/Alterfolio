"""Feature 019 step 5: manual_breakdown, exact Decimal tables from typed parameters (no model)."""

from decimal import Decimal as D
from uuid import uuid4

import pytest

from tests.conftest import USER_B
from tests.test_api import ISIN, app, as_user, body, client  # noqa: F401  (fixtures and helpers)
from tests.test_api_imports import post_csv
from tests.test_charges import SHIPPED
from tests.test_tradebook_import import ALPHA, csv_bytes, r
from app.services.charges_config import load_charges_config

URL = "/api/copilot/breakdown"


def bd(client, **kw):
    return client.post(URL, json=kw)


def col(out, name):
    i = out["columns"].index(name)
    return [row[i] for row in out["rows"]]


def total(out, label):
    return next(t for t in out["totals"] if t["label"] == label)


def manual_world(client):
    client.post("/trades", json=body())  # buy 10 @ 100
    client.post("/trades", json=body(price_per_unit="120", trade_timestamp="2026-01-02T10:00:00Z"))  # buy 10 @ 120
    client.post("/trades", json=body(side="SELL", quantity="5", price_per_unit="130", trade_timestamp="2026-01-03T10:00:00Z"))


def test_a_holding_shows_each_trade_with_running_quantity_and_average_cost(client):
    manual_world(client)
    out = bd(client, kind="holding", isin=ISIN).json()
    assert out["title"] == "Holding breakdown" and len(out["rows"]) == 3
    assert [c["value"] for c in col(out, "Held after")] == ["10.000000", "20.000000", "15.000000"]
    assert [D(c["value"]) for c in col(out, "Average cost after")] == [D(100), D(110), D(110)]
    assert [c["display"] for c in col(out, "Value")] == ["₹1,000.00", "₹1,200.00", "₹650.00"]
    assert total(out, "Bought")["value"] == "2200.000000" and total(out, "Sold")["value"] == "650.000000"
    assert total(out, "Quantity held")["display"] == "15" and D(total(out, "Invested in what is held")["value"]) == D(1650)


def test_every_amount_is_an_exact_decimal_string_and_dates_are_iso(client):
    manual_world(client)
    out = bd(client, kind="holding", isin=ISIN).json()
    for row in out["rows"]:
        assert D(row[3]["value"]) > 0 and D(row[5]["value"]) > 0 and row[0]["value"].count("-") == 2
    assert col(out, "Charge basis")[0]["value"] == "as entered"  # typed trades carry their own charges


def test_a_sale_with_no_earlier_buy_is_flagged_on_its_row(client):
    post_csv(client, csv_bytes(r(1, side="sell", qty="5", ts="2026-01-02T09:30:00")))
    out = bd(client, kind="holding", isin=ALPHA).json()
    assert "5 sold shares have no earlier buy yet" in col(out, "Note")[0]["value"]
    assert col(out, "Held after")[0]["value"] == "0.000000"  # never negative


def test_estimated_charges_are_labelled_and_match_the_charges_report(client, app):
    app.state.charges_config = load_charges_config(SHIPPED)
    post_csv(client, csv_bytes(r(1, qty="10", price="100", ts="2026-01-02T09:30:00"), r(2, side="sell", qty="4", price="120", ts="2026-01-03T09:30:00")))
    out = bd(client, kind="holding", isin=ALPHA).json()
    assert [c["value"] for c in col(out, "Charge basis")] == ["estimated", "estimated"]
    report = client.get("/portfolio/charges").json()
    assert D(total(out, "Charges, estimated")["value"]) == D(report["totals"]["total"])  # one calculation, two views
    assert any("not contract note figures" in n for n in out["notes"])


def test_without_rates_the_charge_cell_says_unavailable_not_zero(client):
    post_csv(client, csv_bytes(r(1, ts="2026-01-02T09:30:00")))
    out = bd(client, kind="holding", isin=ALPHA).json()
    cell = col(out, "Charges")[0]
    assert cell["value"] is None and cell["display"] == "Unavailable" and col(out, "Charge basis")[0]["value"] == "no rates"
    assert total(out, "Charges, estimated")["display"] == "Unavailable"


def test_a_date_range_uses_ist_dates_and_totals_the_slice(client):
    client.post("/trades", json=body(trade_timestamp="2026-01-01T20:00:00Z"))  # 2 Jan 01:30 IST
    client.post("/trades", json=body(side="SELL", quantity="5", price_per_unit="130", trade_timestamp="2026-01-05T10:00:00Z"))
    out = bd(client, kind="date_range", from_date="2026-01-02", to_date="2026-01-04").json()
    assert [c["display"] for c in col(out, "Date")] == ["2 Jan 2026"] and total(out, "Trades")["value"] == "1"
    wide = bd(client, kind="date_range", from_date="2026-01-02", to_date="2026-01-05").json()
    assert total(wide, "Sold less bought")["value"] == "-350.000000"


def test_cashflow_is_credits_and_debits_by_month_and_says_transfers_are_not_modelled(client):
    client.post("/trades", json=body(trade_timestamp="2026-01-05T10:00:00Z"))
    client.post("/trades", json=body(side="SELL", quantity="5", price_per_unit="130", trade_timestamp="2026-02-05T10:00:00Z"))
    out = bd(client, kind="cashflow", from_date="2026-01-01", to_date="2026-03-31").json()
    assert [c["display"] for c in col(out, "Month")] == ["Jan 2026", "Feb 2026"]
    assert [c["value"] for c in col(out, "Net")] == ["-1000.000000", "650.000000"]
    assert (total(out, "Credits")["value"], total(out, "Debits")["value"], total(out, "Net")["value"]) == ("650.000000", "1000.000000", "-350.000000")
    assert "Transfers between accounts are not modelled" in out["notes"][0]


def test_a_batch_lists_only_its_own_rows_and_describes_the_upload(client):
    first = post_csv(client, csv_bytes(r(1, ts="2026-01-02T09:30:00"))).json()
    post_csv(client, csv_bytes(r(2, ts="2026-01-03T09:30:00")), name="second.csv")
    out = bd(client, kind="batch", batch_id=first["import_batch_id"]).json()
    assert total(out, "Trades")["value"] == "1" and "rows imported" in out["notes"][-1] and "synthetic" not in out["notes"][-1]


def test_another_users_batch_and_an_unknown_batch_are_not_found(client, app):
    first = post_csv(client, csv_bytes(r(1, ts="2026-01-02T09:30:00"))).json()
    assert bd(client, kind="batch", batch_id=str(uuid4())).status_code == 404
    as_user(app, USER_B)
    resp = bd(client, kind="batch", batch_id=first["import_batch_id"])
    assert resp.status_code == 404 and resp.json()["detail"]["code"] == "batch_not_found"


def test_as_of_cuts_by_trade_time(client):
    manual_world(client)
    out = bd(client, kind="holding", isin=ISIN, as_of="2026-01-02").json()
    assert len(out["rows"]) == 2 and total(out, "Quantity held")["value"] == "20.000000"


def test_another_users_rows_never_appear(client, app):
    manual_world(client)
    as_user(app, USER_B)
    assert bd(client, kind="holding", isin=ISIN).json()["rows"] == []


@pytest.mark.parametrize("payload", [{"kind": "holding"}, {"kind": "date_range"}, {"kind": "date_range", "from_date": "2026-02-01", "to_date": "2026-01-01"},
                                     {"kind": "cashflow", "from_date": "2000-01-01", "to_date": "2026-01-01"}, {"kind": "batch"}])
def test_bad_parameters_are_422_with_a_code(client, payload):
    resp = bd(client, **payload)
    assert resp.status_code == 422 and resp.json()["detail"]["code"] == "invalid_breakdown_input"


def test_a_user_id_in_the_body_is_refused_and_an_unknown_kind_is_422(client):
    assert bd(client, kind="holding", isin=ISIN, user_id=str(USER_B)).status_code == 422
    assert bd(client, kind="portfolio").status_code == 422


def test_a_slice_that_is_too_large_is_refused_never_truncated(client):
    post_csv(client, csv_bytes(*[r(i, qty="1", ts=f"2026-01-02T09:{i % 60:02d}:00") for i in range(1, 502)]))
    resp = bd(client, kind="date_range", from_date="2026-01-01", to_date="2026-01-31")
    assert resp.status_code == 422 and "narrow the range" in resp.json()["detail"]["message"]
