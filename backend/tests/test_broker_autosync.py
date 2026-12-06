"""Feature 033: the live sync job. Deterministic: it syncs authorised logins while the market is open, stops for a lapsed one,
cools a rate-limited one, and never lets one bad pass stop the next."""

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.api.deps import build_broker_service
from app.api.main import create_app
from app.config import Settings
from app.domain.secret import Secret
from app.domain.timezones import IST
from app.providers.broker.port import RATE_LIMITED, TOKEN_EXPIRED, UNAVAILABLE, BrokerFailure, Credentials
from app.services.broker_autosync import COOL_DOWN, BrokerAutoSync
from tests.conftest import USER_A
from tests.test_broker_sync import ISIN, SECRET, FakeConnector, authorise, trade

OPEN = datetime(2026, 12, 7, 11, 0, tzinfo=IST)  # a Monday, inside 09:15-15:30
CLOSED = datetime(2026, 12, 6, 11, 0, tzinfo=IST)  # the Sunday before


class Counting(FakeConnector):
    def __init__(self):
        super().__init__()
        self.calls = 0
        self.explode = False

    def fetch_trades(self, session, start, end):
        self.calls += 1
        if self.explode:
            raise RuntimeError("secret-looking broker text")
        return super().fetch_trades(session, start, end)


class Clock:
    def __init__(self, now):
        self.now = now

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return Clock(OPEN)


@pytest.fixture
def fake():
    return Counting()


@pytest.fixture
def app(engine, session, id_factory, fake, clock):
    return create_app(
        session_factory=sessionmaker(engine, expire_on_commit=False), settings=Settings(user_id=USER_A, broker_autosync=False), clock=clock,
        id_factory=id_factory, broker_connectors={"fake": fake}, broker_apps={"fake": Credentials("K1", Secret(SECRET))},
    )


@pytest.fixture
def client(app):
    return TestClient(app, follow_redirects=False)


@pytest.fixture
def job(app, clock):
    st = app.state
    return BrokerAutoSync(st.broker_sessions, st.session_factory, lambda s: build_broker_service(st, s), clock)


def last_sync(client):
    return next(b for b in client.get("/brokers").json() if b["code"] == "fake")["last_sync_text"]


def test_nothing_happens_while_the_market_is_closed(client, job, fake, clock):
    authorise(client)
    clock.now = CLOSED
    assert job.run_once() == 0 and fake.calls == 0


def test_nothing_happens_with_no_login(job, fake):
    assert job.run_once() == 0 and fake.calls == 0


def test_an_open_market_syncs_the_authorised_login_and_repeating_is_safe(client, job, fake):
    authorise(client)
    fake.trades = [trade("T1", isin=ISIN)]
    assert job.run_once() == 1
    assert "1 new trade added" in last_sync(client)
    assert job.run_once() == 1
    assert "0 new trades added, 1 already in your ledger" in last_sync(client)


def test_a_lapsed_login_stops_the_job_for_it_and_raises_the_reconnect_state(client, job, fake):
    authorise(client)
    fake.failure = BrokerFailure.of(TOKEN_EXPIRED)
    assert job.run_once() == 0
    b = next(b for b in client.get("/brokers").json() if b["code"] == "fake")
    assert b["connected"] is False and b["needs_reconnect"] is True
    calls = fake.calls
    assert job.run_once() == 0 and fake.calls == calls  # no login, so no call


def test_a_rate_limited_login_cools_down_then_tries_again(client, job, fake, clock):
    authorise(client)
    fake.failure = BrokerFailure.of(RATE_LIMITED)
    job.run_once()
    assert fake.calls == 1
    clock.now = OPEN + timedelta(minutes=1)
    job.run_once()
    assert fake.calls == 1  # still cooling
    fake.failure = None
    clock.now = OPEN + COOL_DOWN + timedelta(seconds=1)
    assert job.run_once() == 1 and fake.calls == 2


def test_an_unavailable_broker_is_skipped_and_tried_again_next_pass(client, job, fake):
    authorise(client)
    fake.failure = BrokerFailure.of(UNAVAILABLE)
    assert job.run_once() == 0
    fake.failure = None
    assert job.run_once() == 1


def test_an_unexpected_error_never_escapes_and_its_text_is_not_logged(client, job, fake, caplog):
    authorise(client)
    fake.explode = True
    assert job.run_once() == 0
    assert "secret-looking" not in caplog.text
    fake.explode = False
    assert job.run_once() == 1


def test_only_a_user_who_holds_a_login_is_synced(app, client, job):
    authorise(client)
    assert app.state.broker_sessions.active() == [(USER_A, "fake")]


def test_the_app_starts_and_stops_cleanly_with_the_job_on(engine, id_factory, fake, clock):
    app = create_app(
        session_factory=sessionmaker(engine, expire_on_commit=False), settings=Settings(user_id=USER_A, broker_autosync=True), clock=clock,
        id_factory=id_factory, broker_connectors={"fake": fake}, broker_apps={"fake": Credentials("K1", Secret(SECRET))},
    )
    with TestClient(app) as c:
        assert c.get("/health").status_code == 200
