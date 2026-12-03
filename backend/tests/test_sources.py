"""Feature 018 step 2: PAN masking, the source registry, typed append-only balances, isolation, no leaks of the raw PAN."""

import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.domain.pan import InvalidPanError, mask_pan
from tests.conftest import T0, USER_B
from tests.test_api import app, as_user, client  # noqa: F401  (fixtures)
from tests.test_api_imports import post_csv
from tests.test_tradebook_import import csv_bytes, r

RAW = "ABCPD1234E"
MASKED = "XXXXX1234E"


# ---- domain -----------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("given", [RAW, RAW.lower(), f"  {RAW} ", "abcPd1234e"])
def test_a_valid_pan_is_masked_to_digits_and_the_last_letter(given):
    assert mask_pan(given) == MASKED


@pytest.mark.parametrize("bad", ["", "ABCPD1234", "ABCPD12345", "ABCXD1234E", "ABCPD1234EE", "12345ABCDE", "ABC-D1234E", None, 12345])
def test_an_invalid_pan_raises_without_echoing_it(bad):
    with pytest.raises(InvalidPanError) as err:
        mask_pan(bad)
    assert str(bad) not in str(err.value) or str(bad) in ("", "None")  # the message is fixed text


# ---- the PAN never leaks ----------------------------------------------------------------------------------------------------

def _every_stored_string(client):
    from sqlalchemy import inspect
    engine = client.app.state.session_factory.kw["bind"]
    out = []
    with engine.connect() as conn:
        for table in inspect(conn).get_table_names():
            for row in conn.execute(text(f'SELECT * FROM "{table}"')):
                out += [str(v) for v in row if v is not None]
    return out


def test_the_raw_pan_is_never_returned_stored_or_logged(client, caplog):
    caplog.set_level(logging.DEBUG)
    resp = client.post("/sources/profiles", json={"label": "Me", "pan": RAW})
    assert resp.status_code == 201 and resp.json()["pan_masked"] == MASKED and RAW not in resp.text
    assert RAW not in client.get("/sources").text
    assert not any(RAW in s or RAW.lower() in s.lower() for s in _every_stored_string(client))
    assert RAW not in caplog.text and RAW not in repr(client.app.state.session_factory)


def test_an_invalid_pan_is_422_and_the_response_does_not_echo_it(client, caplog):
    caplog.set_level(logging.DEBUG)
    typed = "ABCPD1234"  # nine characters: not a PAN
    resp = client.post("/sources/profiles", json={"label": "Me", "pan": typed})
    assert resp.status_code == 422 and resp.json()["detail"]["code"] == "invalid_pan"
    assert typed not in resp.text and typed not in caplog.text
    assert client.get("/sources").json() == []  # nothing was stored


def test_a_profile_needs_no_pan_and_a_blank_pan_means_none(client):
    assert client.post("/sources/profiles", json={"label": "Joint"}).json()["pan_masked"] is None
    assert client.post("/sources/profiles", json={"label": "Other", "pan": "   "}).json()["pan_masked"] is None


def test_the_database_refuses_an_unmasked_pan(client, session):
    from app.models.source import Profile
    from tests.conftest import USER_A
    from uuid import uuid4
    session.add(Profile(id=uuid4(), user_id=USER_A, label="x", pan_masked=RAW, created_at=T0))
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


# ---- registry ---------------------------------------------------------------------------------------------------------------

def make_profile(client, label="Me", pan=RAW):
    return client.post("/sources/profiles", json={"label": label, "pan": pan}).json()


def make_source(client, profile, kind="BANK", name="Savings", **kw):
    return client.post("/sources", json={"profile_id": profile["id"], "kind": kind, "name": name, **kw})


def test_a_source_groups_under_its_profile_with_derived_status(client):
    p = make_profile(client)
    s = make_source(client, p)
    assert s.status_code == 201 and s.json()["side"] == "ASSET" and s.json()["status"] == "NO_DATA"
    assert s.json()["balance_display"] == "Unavailable" and s.json()["basis_text"] == "No balance entered."
    (profile,) = client.get("/sources").json()
    assert profile["pan_masked"] == MASKED and [x["name"] for x in profile["sources"]] == ["Savings"]


def test_loan_and_credit_are_liabilities(client):
    p = make_profile(client)
    assert make_source(client, p, "LOAN", "Home loan").json()["side"] == "LIABILITY"
    assert make_source(client, p, "CREDIT", "Card").json()["side"] == "LIABILITY"


@pytest.mark.parametrize("payload, status", [({"kind": "NOPE"}, 422), ({"name": " "}, 422), ({"name": "x" * 81}, 422),
                                             ({"kind": "BANK", "broker_code": "ZERODHA"}, 422)])
def test_bad_source_input_is_422(client, payload, status):
    p = make_profile(client)
    body = {"profile_id": p["id"], "kind": "BANK", "name": "ok", **payload}
    assert client.post("/sources", json=body).status_code == status


def test_another_users_profile_is_not_found(client, app):
    p = make_profile(client)
    as_user(app, USER_B)
    resp = make_source(client, p)
    assert resp.status_code == 404 and resp.json()["detail"]["code"] == "source_not_found"
    assert client.get("/sources").json() == []


# ---- balances: typed, dated, append-only -------------------------------------------------------------------------------------

def put(client, source, amount, as_of="2025-12-10"):
    return client.post(f"/sources/{source['id']}/balances", json={"as_of": as_of, "amount": amount})


def test_a_balance_is_shown_as_entered_and_dated(client):
    s = make_source(client, make_profile(client)).json()
    out = put(client, s, "125000.50").json()
    assert out["amount_display"] == "₹1,25,000.50" and out["as_of_display"] == "10 Dec 2025"
    (profile,) = client.get("/sources").json()
    (src,) = profile["sources"]
    assert src["balance_display"] == "₹1,25,000.50" and src["basis_text"] == "As you entered, on 10 Dec 2025."


def test_a_correction_is_a_new_row_and_the_latest_recorded_wins_for_the_same_date(client, app):
    s = make_source(client, make_profile(client)).json()
    put(client, s, "100")
    app.state.clock = lambda: T0 + timedelta(days=2)
    put(client, s, "150")
    history = client.get(f"/sources/{s['id']}/balances").json()
    assert [h["amount"] for h in history] == ["150.000000", "100.000000"]  # nothing was overwritten
    assert client.get("/sources").json()[0]["sources"][0]["balance"] == "150.000000"


def test_balances_dated_after_as_of_are_ignored(client):
    s = make_source(client, make_profile(client)).json()
    put(client, s, "100", "2025-11-10")
    put(client, s, "900", "2025-12-20")
    at = lambda day: client.get("/sources", params={"as_of": day}).json()[0]["sources"][0]["balance"]  # noqa: E731
    assert at("2025-12-01") == "100.000000" and at("2025-12-31") == "900.000000" and at("2025-10-31") is None


@pytest.mark.parametrize("amount", ["-1", "1000000000000000", "abc", 12.5, True])
def test_bad_amounts_are_422(client, amount):
    s = make_source(client, make_profile(client)).json()
    assert put(client, s, amount).status_code == 422


def test_a_future_dated_balance_is_refused(client, clock):
    s = make_source(client, make_profile(client)).json()
    assert put(client, s, "1", (clock().date() + timedelta(days=30)).isoformat()).status_code == 422


def test_balances_are_user_scoped(client, app):
    s = make_source(client, make_profile(client)).json()
    put(client, s, "100")
    as_user(app, USER_B)
    assert put(client, s, "5").status_code == 404
    assert client.get(f"/sources/{s['id']}/balances").status_code == 404


def test_there_is_no_update_or_delete_route_for_sources():
    from app.api.main import create_app
    from app.config import Settings
    api = create_app(session_factory=lambda: None, settings=Settings())
    methods = {m for route in api.routes if getattr(route, "path", "").startswith("/sources") for m in route.methods}
    assert methods <= {"GET", "POST"}


# ---- status is derived, never claimed ----------------------------------------------------------------------------------------

def test_a_typed_source_goes_stale_after_45_days_but_keeps_its_figure(client, app):
    s = make_source(client, make_profile(client)).json()
    put(client, s, "100")
    assert client.get("/sources").json()[0]["sources"][0]["status"] == "CURRENT"
    app.state.clock = lambda: T0 + timedelta(days=50)
    src = client.get("/sources").json()[0]["sources"][0]
    assert src["status"] == "STALE" and src["balance"] == "100.000000" and "last entered" in src["status_text"]


def test_a_broker_source_reads_the_newest_import_not_a_claimed_sync(client):
    p = make_profile(client)
    b = make_source(client, p, "BROKER", "Zerodha", broker_code="zerodha").json()
    assert b["status"] == "NO_DATA" and b["broker_code"] == "ZERODHA"
    post_csv(client, csv_bytes(r(1)))
    src = client.get("/sources").json()[0]["sources"][0]
    assert src["status"] == "CURRENT" and src["last_updated_at"] is not None and src["basis_text"].startswith("Its value comes from")


def test_the_migration_creates_the_three_tables():
    import argparse
    import io
    from alembic import command
    from tests.test_migration import PG_URL, alembic_config
    cfg = alembic_config()
    cfg.cmd_opts = argparse.Namespace(x=[f"url={PG_URL}"])
    cfg.output_buffer = io.StringIO()
    command.upgrade(cfg, "head", sql=True)
    sql = cfg.output_buffer.getvalue()
    assert "CREATE TABLE profiles" in sql and "CREATE TABLE sources" in sql and "CREATE TABLE source_balances" in sql
    assert "substr(pan_masked, 1, 5) = 'XXXXX'" in sql
