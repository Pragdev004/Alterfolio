"""Feature 033: connect, authorise and sync through the API with a fake connector (no network, no real broker)."""

import logging
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from itertools import count
from urllib.parse import parse_qs, urlparse
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.api.deps import get_current_user_id
from app.api.main import create_app
from app.config import Settings
from app.domain.enums import Exchange, TradeSide
from app.domain.secret import Secret
from app.providers.broker import port as broker_port
from app.providers.broker.port import (
    BAD_CREDENTIALS, TOKEN_EXPIRED, Authorise, BrokerFailure, BrokerInfo, BrokerSession, BrokerTrade, Credentials, TradesResult,
)
from tests.conftest import USER_A, USER_B
from tests.test_api_imports import post_csv
from tests.test_tradebook_import import csv_bytes, r

NOW = datetime(2026, 12, 4, 6, 0, tzinfo=timezone.utc)
ISIN = "INE009A01021"
SECRET = "super-secret-value-123"
TOKEN = "pasted-token-value-456"


def trade(tid, symbol="INFY", side=TradeSide.BUY, qty="10", price="1450.5", isin=None, day=4):
    return BrokerTrade(symbol=symbol, exchange=Exchange.NSE, isin=isin, side=side, quantity=Decimal(qty), price=Decimal(price),
                       timestamp=datetime(2026, 12, day, 4, 0, tzinfo=timezone.utc), trade_id=tid, order_id=f"O{tid}")


class FakeConnector:
    info = BrokerInfo(code="fake", name="Fake Broker", auth="redirect", fields=("api_key", "api_secret"), history_days=0,
                      limit_text="Only today's trades.", setup_text="Make an app.", setup_url=None)

    def __init__(self):
        self.trades: list[BrokerTrade] = []
        self.failure: BrokerFailure | None = None
        self.covered: tuple[date, date] | None = None

    def begin(self, creds, redirect_uri, state):
        return Authorise("redirect", f"https://broker.example/login?key={creds.api_key}&state={state}")

    def complete(self, creds, params):
        if params.get("request_token") != "ok":
            return BrokerFailure.of(BAD_CREDENTIALS)
        return BrokerSession("fake", creds.api_key, Secret("tok"))

    def fetch_trades(self, session, start, end):
        if self.failure:
            return self.failure
        c = self.covered
        return TradesResult(tuple(self.trades), c[0] if c else None, c[1] if c else None, ignored=2)


class TokenConnector(FakeConnector):
    info = BrokerInfo(code="tok", name="Token Broker", auth="paste", fields=("access_token",), history_days=0,
                      limit_text="Day only.", setup_text="Make a token.", setup_url="https://broker.example/settings")

    def complete(self, creds, params):
        return BrokerSession("tok", "", Secret(params["access_token"]))


class BareConnector(FakeConnector):
    """A redirect broker whose app has not been registered on this server yet."""

    info = BrokerInfo(code="bare", name="Bare Broker", auth="redirect", fields=("api_key", "api_secret"), history_days=0,
                      limit_text="Day only.", setup_text="Register an app.", setup_url=None)


@pytest.fixture
def fake():
    return FakeConnector()


@pytest.fixture
def app(engine, session, id_factory, fake):
    ticks = count()
    return create_app(
        session_factory=sessionmaker(engine, expire_on_commit=False), settings=Settings(user_id=USER_A),
        clock=lambda: NOW + timedelta(seconds=next(ticks)), id_factory=id_factory,
        broker_connectors={"fake": fake, "tok": TokenConnector(), "bare": BareConnector()},
        broker_apps={"fake": Credentials("K1", Secret(SECRET))},  # Alterfolio's own app, as the server settings would supply it
    )


@pytest.fixture
def client(app):
    return TestClient(app, follow_redirects=False)


def authorise(client, fake_trades=None, fake=None):
    """Steps 2 and 3: connect, then the broker sends the browser back with the state it was given."""
    out = client.post("/brokers/fake/connect")
    assert out.status_code == 200, out.text
    state = parse_qs(urlparse(out.json()["url"]).query)["state"][0]
    return client.get("/brokers/fake/callback", params={"request_token": "ok", "state": state}), state


def test_the_catalogue_says_what_each_broker_can_do_and_that_none_is_connected(client):
    body = {b["code"]: b for b in client.get("/brokers").json()}
    assert body["fake"]["limit_text"] == "Only today's trades." and body["fake"]["connected"] is False
    assert body["fake"]["redirect_uri"] == "http://127.0.0.1:8000/brokers/fake/callback"
    assert body["tok"]["auth"] == "paste" and body["tok"]["fields"] == ["access_token"]
    assert (body["fake"]["configured"], body["tok"]["configured"], body["bare"]["configured"]) == (True, True, False)


def test_a_broker_with_no_registered_app_says_so_instead_of_asking_the_user_for_keys(client):
    out = client.post("/brokers/bare/connect")
    assert out.status_code == 409 and out.json()["detail"]["code"] == "not_configured"
    assert "docs/broker-app-registration.md" in out.json()["detail"]["message"]


def test_two_clicks_connect_a_broker_with_no_typed_key_and_the_app_secret_never_comes_back(client, caplog):
    caplog.set_level(logging.DEBUG)
    out = client.post("/brokers/fake/connect")
    assert out.json()["kind"] == "redirect" and SECRET not in out.text
    state = parse_qs(urlparse(out.json()["url"]).query)["state"][0]
    back = client.get("/brokers/fake/callback", params={"request_token": "ok", "state": state})
    assert back.status_code == 303 and back.headers["location"] == "http://localhost:5173/sources?broker=fake&result=connected"
    listed = client.get("/brokers")
    one = next(b for b in listed.json() if b["code"] == "fake")
    assert one["connected"] is True and one["connected_text"].startswith("Authorised ")
    server_logs = "\n".join(rec.getMessage() for rec in caplog.records if rec.name.startswith("app"))  # the test client logs its own URLs
    assert SECRET not in listed.text and SECRET not in caplog.text and "request_token" not in server_logs


def test_a_callback_with_the_wrong_state_connects_nothing(client):
    client.post("/brokers/fake/connect")
    back = client.get("/brokers/fake/callback", params={"request_token": "ok", "state": "forged"})
    assert back.headers["location"].endswith("result=state_mismatch")
    assert next(b for b in client.get("/brokers").json() if b["code"] == "fake")["connected"] is False


def test_a_callback_nobody_started_is_refused(client):
    back = client.get("/brokers/fake/callback", params={"request_token": "ok"})
    assert back.headers["location"].endswith("result=not_started")


def test_a_broker_that_refuses_the_login_leaves_it_unconnected(client):
    out = client.post("/brokers/fake/connect")
    state = parse_qs(urlparse(out.json()["url"]).query)["state"][0]
    back = client.get("/brokers/fake/callback", params={"request_token": "bad", "state": state})
    assert back.headers["location"].endswith("result=bad_credentials")


def test_sync_stores_trades_with_isin_from_the_users_own_earlier_trades_and_is_idempotent(client, fake):
    assert post_csv(client, csv_bytes(r(1, isin=ISIN, symbol="INFY", ts="2026-03-02T09:30:00"))).status_code == 201
    authorise(client)
    fake.trades = [trade("T1"), trade("T2", side=TradeSide.SELL, qty="5", price="1500")]
    first = client.post("/brokers/fake/sync")
    assert first.status_code == 200 and first.json()["imported"] == 2 and first.json()["duplicates"] == 0
    assert first.json()["text"] == "2 new trades added, 0 already in your ledger, 2 non-equity trades left out."
    again = client.post("/brokers/fake/sync")
    assert again.json()["imported"] == 0 and again.json()["duplicates"] == 2
    one = next(b for b in client.get("/brokers").json() if b["code"] == "fake")
    assert one["last_sync_text"].startswith("Last sync ") and "already in your ledger" in one["last_sync_text"]
    held = client.get("/portfolio/holdings").json()  # CSV buy 10 + synced buy 10 - synced sell 5, all one INFY position
    assert [h["isin"] for h in held] == [ISIN] and "15" in str(held[0]["quantity"])


def test_a_trade_with_no_known_isin_is_reported_not_stored_or_guessed(client, fake):
    authorise(client)
    fake.trades = [trade("T1", symbol="NEWCO"), trade("T2", symbol="OTHER", isin="INE111A01011")]
    out = client.post("/brokers/fake/sync").json()
    assert out["imported"] == 1 and out["rejected_total"] == 1
    assert out["rejected"][0]["code"] == "isin_unresolved" and "NEWCO" in out["rejected"][0]["message"]
    assert "not stored" in out["text"]


def test_a_broker_isin_that_is_malformed_is_rejected(client, fake):
    authorise(client)
    fake.trades = [trade("T1", isin="not-an-isin")]
    out = client.post("/brokers/fake/sync").json()
    assert out["imported"] == 0 and out["rejected"][0]["code"] == "invalid_trade"


def test_a_trade_with_a_zero_price_is_rejected_like_a_csv_row(client, fake):
    authorise(client)
    fake.trades = [trade("T1", isin=ISIN, price="0")]
    out = client.post("/brokers/fake/sync").json()
    assert out["imported"] == 0 and out["rejected"][0]["code"] == "invalid_trade"


def test_a_range_answer_is_recorded_as_covered_even_with_no_trades(client, fake):
    authorise(client)
    fake.trades = []
    fake.covered = (date(2026, 12, 1), date(2026, 12, 4))
    assert client.post("/brokers/fake/sync").json()["imported"] == 0
    coverage = client.get("/imports/status").json()["coverage"]
    assert [(c["from_date"], c["to_date"]) for c in coverage] == [("2026-12-01", "2026-12-04")]


def test_a_day_only_sync_with_no_trades_claims_no_coverage(client, fake):
    authorise(client)
    fake.trades = []
    client.post("/brokers/fake/sync")
    assert client.get("/imports/status").json()["coverage"] == []


def test_an_expired_login_says_so_and_needs_only_the_third_step_again(client, fake):
    authorise(client)
    fake.failure = BrokerFailure.of(TOKEN_EXPIRED)
    out = client.post("/brokers/fake/sync")
    assert out.status_code == 409 and out.json()["detail"]["code"] == "token_expired"
    assert next(b for b in client.get("/brokers").json() if b["code"] == "fake")["connected"] is False


def test_sync_before_connecting_is_refused(client):
    out = client.post("/brokers/fake/sync")
    assert out.status_code == 409 and out.json()["detail"]["code"] == "not_connected"


def test_an_unknown_broker_is_404(client):
    assert client.post("/brokers/nope/sync").status_code == 404
    assert client.post("/brokers/nope/connect").status_code == 404


def test_a_broker_failure_is_a_bad_gateway_with_fixed_text(client, fake):
    authorise(client)
    fake.failure = BrokerFailure.of("unavailable")
    out = client.post("/brokers/fake/sync")
    assert out.status_code == 502 and out.json()["detail"]["message"] == "The broker did not answer. Try again shortly."


def test_a_pasted_token_connects_a_token_broker_and_is_never_returned(client):
    out = client.post("/brokers/tok/token", json={"access_token": TOKEN})
    assert out.status_code == 200 and out.json()["connected"] is True and TOKEN not in out.text
    assert client.post("/brokers/fake/token", json={"access_token": TOKEN}).status_code == 422  # a redirect broker takes no pasted token


def test_disconnect_forgets_the_login(client):
    authorise(client)
    assert client.delete("/brokers/fake").status_code == 204
    assert next(b for b in client.get("/brokers").json() if b["code"] == "fake")["connected"] is False


def test_another_user_sees_nothing_of_a_connection_and_cannot_sync_it(app, client, fake):
    authorise(client)
    fake.trades = [trade("T1", isin=ISIN)]
    app.dependency_overrides[get_current_user_id] = lambda: USER_B
    assert next(b for b in client.get("/brokers").json() if b["code"] == "fake")["connected"] is False
    assert client.post("/brokers/fake/sync").status_code == 409
    app.dependency_overrides[get_current_user_id] = lambda: USER_A
    assert client.post("/brokers/fake/sync").json()["imported"] == 1


def test_connection_state_lives_in_memory_and_never_in_the_database(app, client, session):
    authorise(client)
    from sqlalchemy import text
    dump = " ".join(str(row) for table in ("trades", "import_batches", "sources", "profiles")
                    for row in session.execute(text(f"select * from {table}")))
    assert SECRET not in dump


def test_the_port_has_no_way_to_place_or_change_an_order():
    members = {n.lower() for n in dir(broker_port.BrokerConnector) if not n.startswith("_")} | set(broker_port.BrokerConnector.__annotations__)
    assert members == {"info", "begin", "complete", "fetch_trades"}
    assert not any(word in m for m in members for word in ("order", "place", "cancel", "modify", "buy", "sell"))


def test_a_broker_with_no_history_step_says_none(client):
    b = next(b for b in client.get("/brokers").json() if b["code"] == "fake")
    assert b["history_url"] is None and b["history_text"] is None
