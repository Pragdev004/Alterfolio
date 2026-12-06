"""Feature 033: bring your own app. A user pastes the key and secret of their own app; they are used for that login only, held in memory,
never returned or logged, and Reconnect reuses them without typing. Another user never sees or uses them."""

from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.api.deps import get_current_user_id
from app.api.main import create_app
from app.config import Settings
from app.domain.secret import Secret
from app.providers.broker.port import TOKEN_EXPIRED, BrokerFailure, BrokerInfo, BrokerSession, Credentials, GuideStep
from app.providers.broker.zerodha import INFO as ZERODHA
from tests.conftest import USER_A, USER_B
from tests.test_broker_sync import SECRET, FakeConnector

MY_KEY = "MyOwnKey12345678"
MY_SECRET = "my-own-secret-value-abcdef-0123456789"


class Guided(FakeConnector):
    """Records which app each step was given, and has a guide."""

    info = BrokerInfo(code="fake", name="Fake Broker", auth="redirect", fields=("api_key", "api_secret"), history_days=0,
                      limit_text="Only today's trades.", setup_text="Make an app.", setup_url=None,
                      own_app_guide=(GuideStep("Make the app", "Use these values.", url="https://broker.example/create",
                                               copy=(("Redirect URL", "{redirect_uri}"),)),))

    def __init__(self):
        super().__init__()
        self.began: list[str] = []
        self.completed: list[str] = []

    def begin(self, creds, redirect_uri, state):
        self.began.append(creds.api_key)
        return super().begin(creds, redirect_uri, state)

    def complete(self, creds, params):
        self.completed.append(creds.api_key)
        return BrokerSession("fake", creds.api_key, Secret("tok"))


@pytest.fixture
def fake():
    return Guided()


@pytest.fixture
def app(engine, session, id_factory, fake):
    return create_app(
        session_factory=sessionmaker(engine, expire_on_commit=False), settings=Settings(user_id=USER_A, broker_autosync=False),
        id_factory=id_factory, broker_connectors={"fake": fake}, broker_apps={"fake": Credentials("SERVERKEY", Secret(SECRET))},
    )


@pytest.fixture
def client(app):
    return TestClient(app, follow_redirects=False)


def own_app(client, key=MY_KEY, secret=MY_SECRET):
    return client.post("/brokers/fake/connect", json={"api_key": key, "api_secret": secret})


def callback(client, url):
    state = parse_qs(urlparse(url).query)["state"][0]
    return client.get("/brokers/fake/callback", params={"request_token": "ok", "state": state})


def test_the_users_own_app_starts_the_login_and_finishes_it(client, fake):
    out = own_app(client)
    assert out.status_code == 200 and f"key={MY_KEY}" in out.json()["url"]
    assert callback(client, out.json()["url"]).headers["location"].endswith("result=connected")
    assert fake.began == [MY_KEY] and fake.completed == [MY_KEY]  # never the server's app
    assert next(b for b in client.get("/brokers").json() if b["code"] == "fake")["connected"] is True


def test_no_body_still_uses_the_servers_app(client, fake):
    out = client.post("/brokers/fake/connect")
    assert out.status_code == 200 and fake.began == ["SERVERKEY"]
    assert client.post("/brokers/fake/connect", json={}).status_code == 200  # the screen sends an empty object for one-click
    assert fake.began == ["SERVERKEY", "SERVERKEY"]


def test_the_secret_is_never_returned_or_logged(client, caplog):
    out = own_app(client)
    callback(client, out.json()["url"])
    everything = out.text + client.get("/brokers").text + caplog.text
    assert MY_SECRET not in everything


def test_reconnect_reuses_the_users_own_app_without_typing(client, fake):
    callback(client, own_app(client).json()["url"])
    fake.failure = BrokerFailure.of(TOKEN_EXPIRED)
    client.post("/brokers/fake/sync")  # the login lapses, the stored app stays
    again = client.post("/brokers/fake/connect")
    assert again.status_code == 200 and fake.began[-1] == MY_KEY


def test_disconnect_forgets_the_users_own_app(client, fake):
    callback(client, own_app(client).json()["url"])
    client.delete("/brokers/fake")
    client.post("/brokers/fake/connect")
    assert fake.began[-1] == "SERVERKEY"  # back to the server's app, not the old user app


@pytest.mark.parametrize("body", [
    {"api_key": "short", "api_secret": MY_SECRET},
    {"api_key": "has spaces in it!!", "api_secret": MY_SECRET},
    {"api_key": MY_KEY, "api_secret": "tiny"},
    {"api_key": MY_KEY},
    {"api_secret": MY_SECRET},  # a missing field: FastAPI's error would otherwise quote the whole body
])
def test_a_malformed_app_is_refused_and_the_secret_is_not_echoed(client, body):
    out = client.post("/brokers/fake/connect", json=body)
    assert out.status_code == 422 and MY_SECRET not in out.text


def test_another_user_cannot_use_or_inherit_the_users_own_app(app, client, fake):
    own_app(client)
    app.dependency_overrides[get_current_user_id] = lambda: USER_B
    client.post("/brokers/fake/connect")
    assert fake.began == [MY_KEY, "SERVERKEY"]  # user B got the server's app, never A's


def test_with_no_server_app_and_no_own_app_the_connect_says_what_to_do(engine, session, id_factory, fake):
    bare = create_app(session_factory=sessionmaker(engine, expire_on_commit=False), settings=Settings(user_id=USER_A, broker_autosync=False),
                      id_factory=id_factory, broker_connectors={"fake": fake}, broker_apps={})
    out = TestClient(bare).post("/brokers/fake/connect")
    assert out.status_code == 409 and out.json()["detail"]["code"] == "not_configured" and "guide" in out.json()["detail"]["message"]


def test_the_guide_reaches_the_screen_with_the_redirect_address_filled_in(client):
    b = next(b for b in client.get("/brokers").json() if b["code"] == "fake")
    step = b["own_app_guide"][0]
    assert step["title"] == "Make the app" and step["url"] == "https://broker.example/create"
    assert step["copies"] == [{"label": "Redirect URL", "value": b["redirect_uri"]}]


def test_zerodha_has_a_guide_that_names_both_errors_users_hit():
    titles = [s.title for s in ZERODHA.own_app_guide]
    assert titles[0].startswith("Open Kite Connect") and any("Personal" in t for t in titles)
    text = " ".join(s.body for s in ZERODHA.own_app_guide)
    assert "not enabled for the app" in text and "expired" in text and "memory only" in text
    copied = {label: value for s in ZERODHA.own_app_guide for label, value in s.copy}
    assert copied["Redirect URL"] == "{redirect_uri}" and copied["App name"] == "Alterfolio"
