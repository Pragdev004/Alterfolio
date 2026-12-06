"""Feature 033: the reconnect state. A lapsed login (a broker said so) or a daily login past its reset says so in words,
and one authorisation clears it. The 06:00 IST rule is stated from public docs and is not live-verified (plan 033, Phase 0)."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.api.deps import get_current_user_id
from app.api.main import create_app
from app.config import Settings
from app.domain.broker_login import daily_login_lapsed
from app.domain.secret import Secret
from app.domain.timezones import IST
from app.providers.broker.port import TOKEN_EXPIRED, BrokerFailure, BrokerInfo, Credentials
from tests.conftest import USER_A, USER_B
from tests.test_broker_sync import SECRET, FakeConnector, authorise

IST_NOON = datetime(2026, 12, 4, 12, 0, tzinfo=IST)


def ist(day, hour, minute=0):
    return datetime(2026, 12, day, hour, minute, tzinfo=IST)


class DailyConnector(FakeConnector):
    info = BrokerInfo(code="fake", name="Fake Broker", auth="redirect", fields=("api_key", "api_secret"), history_days=0,
                      limit_text="Only today's trades.", setup_text="Make an app.", setup_url=None, daily_login=True)


class Clock:
    def __init__(self, now):
        self.now = now

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return Clock(IST_NOON)


@pytest.fixture
def fake():
    return DailyConnector()


@pytest.fixture
def client(engine, session, id_factory, fake, clock):
    app = create_app(
        session_factory=sessionmaker(engine, expire_on_commit=False), settings=Settings(user_id=USER_A), clock=clock,
        id_factory=id_factory, broker_connectors={"fake": fake}, broker_apps={"fake": Credentials("K1", Secret(SECRET))},
    )
    return TestClient(app, follow_redirects=False)


def broker(client):
    return next(b for b in client.get("/brokers").json() if b["code"] == "fake")


# ---- the pure rule ------------------------------------------------------------------------------------------------------

def test_a_daily_login_lapses_at_the_first_six_am_after_it_was_made():
    made = ist(4, 12)
    assert not daily_login_lapsed(made, ist(5, 5, 59))
    assert daily_login_lapsed(made, ist(5, 6, 0))
    assert daily_login_lapsed(made, ist(7, 9))


def test_a_login_made_before_six_lapses_at_six_the_same_morning():
    assert not daily_login_lapsed(ist(4, 5, 0), ist(4, 5, 59))
    assert daily_login_lapsed(ist(4, 5, 0), ist(4, 6, 0))


def test_the_rule_refuses_a_naive_instant():
    with pytest.raises(ValueError):
        daily_login_lapsed(datetime(2026, 12, 4, 12, 0), ist(5, 7))


def test_the_rule_reads_utc_instants_in_indian_time():
    made_utc = ist(4, 12).astimezone(timezone.utc)
    assert daily_login_lapsed(made_utc, ist(5, 6, 0).astimezone(timezone.utc))


# ---- through the API ------------------------------------------------------------------------------------------------------

def test_nothing_to_reconnect_before_the_first_connection(client):
    b = broker(client)
    assert b["needs_reconnect"] is False and b["reconnect_text"] is None


def test_a_fresh_login_needs_no_reconnect(client):
    authorise(client)
    b = broker(client)
    assert b["connected"] is True and b["needs_reconnect"] is False


def test_a_daily_login_probably_expired_overnight_says_so_and_stays_connected(client, clock):
    authorise(client)
    clock.now = ist(5, 7, 0)
    b = broker(client)
    assert b["needs_reconnect"] is True and b["connected"] is True
    assert "probably expired" in b["reconnect_text"] and "Fake Broker" in b["reconnect_text"]


def test_a_broker_that_says_the_login_ended_needs_a_reconnect_until_authorised_again(client, fake, clock):
    authorise(client)
    fake.failure = BrokerFailure.of(TOKEN_EXPIRED)
    assert client.post("/brokers/fake/sync").status_code == 409
    b = broker(client)
    assert b["connected"] is False and b["needs_reconnect"] is True
    assert b["reconnect_text"] == "Your Fake Broker login has expired. Reconnect to keep syncing."
    fake.failure = None
    authorise(client)
    again = broker(client)
    assert again["connected"] is True and again["needs_reconnect"] is False and again["reconnect_text"] is None


def test_reconnecting_a_lapsed_daily_login_clears_the_state(client, clock):
    authorise(client)
    clock.now = ist(5, 7, 0)
    assert broker(client)["needs_reconnect"] is True
    authorise(client)
    assert broker(client)["needs_reconnect"] is False


def test_disconnecting_forgets_the_lapse(client, fake):
    authorise(client)
    fake.failure = BrokerFailure.of(TOKEN_EXPIRED)
    client.post("/brokers/fake/sync")
    assert client.delete("/brokers/fake").status_code == 204
    assert broker(client)["needs_reconnect"] is False


def test_the_reconnect_payload_carries_no_secret(client, fake):
    authorise(client)
    fake.failure = BrokerFailure.of(TOKEN_EXPIRED)
    client.post("/brokers/fake/sync")
    assert SECRET not in client.get("/brokers").text


def test_another_user_does_not_see_a_lapse_that_is_not_theirs(client, fake, clock):
    authorise(client)
    clock.now = ist(5, 7, 0)
    assert broker(client)["needs_reconnect"] is True
    client.app.dependency_overrides[get_current_user_id] = lambda: USER_B
    other = broker(client)
    assert other["needs_reconnect"] is False and other["connected"] is False
