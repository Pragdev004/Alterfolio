"""Feature 034: the sign-in HTTP surface, the cookie, and how a signed-in user relates to the local ledger."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.api.main import create_app
from app.config import Settings
from app.domain.auth import OtpDeliveryError
from tests.auth_helpers import FakeSender, MutableClock
from tests.conftest import USER_A, USER_B
from tests.test_api import body as trade_body

COOKIE = "alterfolio_session"
PHONE = "9876543210"
GENERIC = "That code is not valid or has expired. Ask for a new one."


def build(engine, id_factory, sender, now, **settings):
    return create_app(session_factory=sessionmaker(engine, expire_on_commit=False), settings=Settings(user_id=USER_A, **settings),
                      clock=now, id_factory=id_factory, otp_sender=sender)


@pytest.fixture
def sender():
    return FakeSender()


@pytest.fixture
def now():
    return MutableClock()


@pytest.fixture
def client(engine, session, id_factory, sender, now):
    return TestClient(build(engine, id_factory, sender, now))


def ask(client, identifier=PHONE, channel="phone"):
    return client.post("/api/auth/otp/request", json={"channel": channel, "identifier": identifier})


def verify(client, sender, identifier=PHONE, channel="phone", code=None, **extra):
    return client.post("/api/auth/otp/verify", json={"channel": channel, "identifier": identifier, "code": code or sender.last_code, **extra})


def sign_in(client, sender, identifier=PHONE, channel="phone", **extra):
    assert ask(client, identifier, channel).status_code == 200
    r = verify(client, sender, identifier, channel, **extra)
    assert r.status_code == 200, r.text
    return r


# ---- asking for a code -----------------------------------------------------------------------------------------------

def test_asking_for_a_code_reports_where_it_went_and_never_returns_it(engine, session, id_factory, now):
    dev = FakeSender(dev_mode=True)
    r = ask(TestClient(build(engine, id_factory, dev, now)))
    assert r.status_code == 200
    assert r.json() == {"channel": "phone", "masked": "+91 ******3210", "expires_in_seconds": 600, "resend_after_seconds": 60, "dev_mode": True}
    assert dev.last_code not in r.text and PHONE not in r.text


def test_a_bad_identifier_is_422_with_a_code(client):
    r = ask(client, "12345")
    assert r.status_code == 422 and r.json()["detail"]["code"] == "invalid_identifier"
    assert ask(client, "nope", "email").status_code == 422
    assert client.post("/api/auth/otp/request", json={"channel": "fax", "identifier": PHONE}).status_code == 422
    assert client.post("/api/auth/otp/request", json={"channel": "phone", "identifier": PHONE, "extra": 1}).status_code == 422


def test_asking_again_too_soon_is_429_with_retry_after(client, now):
    ask(client)
    now.advance(seconds=20)
    r = ask(client)
    assert r.status_code == 429 and r.json()["detail"]["code"] == "otp_rate_limited"
    assert r.json()["detail"]["retry_after"] == 40 and r.headers["retry-after"] == "40"


@pytest.mark.parametrize("failure,status,code", [(OtpDeliveryError("delivery_failed", "Could not send."), 502, "otp_delivery_failed"),
                                                 (OtpDeliveryError("channel_not_configured", "Not set up."), 503, "otp_channel_not_configured")])
def test_a_delivery_problem_is_a_clear_error_and_can_be_retried(client, sender, failure, status, code):
    sender.fail_with = failure
    r = ask(client)
    assert r.status_code == status and r.json()["detail"] == {"code": code, "message": str(failure)}
    sender.fail_with = None
    assert ask(client).status_code == 200  # nothing was charged to the allowance


# ---- signing in ------------------------------------------------------------------------------------------------------

def test_the_right_code_signs_in_and_sets_a_http_only_lax_cookie(client, sender):
    r = sign_in(client, sender)
    out = r.json()
    assert out["is_new"] is True and out["account"]["masked_identifier"] == "+91 ******3210" and out["account"]["channel"] == "phone"
    header = r.headers["set-cookie"]
    assert header.startswith(f"{COOKIE}=") and "HttpOnly" in header and "SameSite=lax" in header and "Path=/" in header
    assert "Max-Age=2592000" in header and "Secure" not in header
    token = client.cookies.get(COOKIE)
    assert token and token not in r.text and PHONE not in r.text


def test_the_cookie_is_secure_when_the_server_says_it_runs_over_https(engine, session, id_factory, sender, now):
    c = TestClient(build(engine, id_factory, sender, now, auth_cookie_secure=True), base_url="https://testserver")
    assert "Secure" in sign_in(c, sender).headers["set-cookie"]


def test_a_wrong_code_is_401_and_reads_like_every_other_failure(client, sender):
    ask(client)
    wrong = "000000" if sender.last_code != "000000" else "111111"
    r = verify(client, sender, code=wrong)
    assert r.status_code == 401 and r.json()["detail"] == {"code": "otp_invalid", "message": GENERIC}
    assert verify(client, sender, identifier="9123456789").json()["detail"]["message"] == GENERIC  # never asked for that number
    assert COOKIE not in client.cookies


def test_failed_attempts_are_remembered_between_requests(client, sender):
    ask(client)
    right = sender.last_code
    wrong = "000000" if right != "000000" else "111111"
    for _ in range(5):
        assert verify(client, sender, code=wrong).status_code == 401
    assert verify(client, sender, code=right).status_code == 401  # burnt by the five misses


def test_a_bad_name_is_422_and_the_code_survives(client, sender):
    ask(client)
    r = verify(client, sender, display_name="x" * 41)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "invalid_profile"
    assert verify(client, sender).status_code == 200


def test_onboarding_names_are_saved_on_first_sign_in(client, sender):
    out = sign_in(client, sender, display_name="Asha K", investor_label="Long-term").json()["account"]
    assert (out["display_name"], out["investor_label"], out["needs_onboarding"]) == ("Asha K", "Long-term", False)


def test_an_unknown_field_in_the_body_is_refused(client, sender):
    ask(client)
    r = client.post("/api/auth/otp/verify", json={"channel": "phone", "identifier": PHONE, "code": sender.last_code, "user_id": str(USER_B)})
    assert r.status_code == 422


# ---- who am I --------------------------------------------------------------------------------------------------------

def test_me_says_signed_out_with_a_200_not_an_error(client):
    r = client.get("/api/auth/me")
    assert r.status_code == 200 and r.json() == {"signed_in": False, "auth_required": False, "account": None}


def test_me_returns_the_account_after_sign_in_and_nothing_after_the_cookie_is_dropped(client, sender):
    sign_in(client, sender)
    me = client.get("/api/auth/me").json()
    assert me["signed_in"] is True and me["account"]["masked_identifier"] == "+91 ******3210" and me["account"]["theme_preference"] == "dark"
    assert "phone" not in me["account"] and "email" not in me["account"]  # only the masked form leaves the server
    client.cookies.clear()
    assert client.get("/api/auth/me").json()["signed_in"] is False


def test_an_expired_session_is_signed_out(client, sender, now):
    sign_in(client, sender)
    now.advance(days=31)
    assert client.get("/api/auth/me").json()["signed_in"] is False


# ---- the profile -----------------------------------------------------------------------------------------------------

def test_a_signed_in_user_saves_their_profile_and_it_persists(client, sender):
    sign_in(client, sender)
    r = client.patch("/api/auth/profile", json={"display_name": "Asha K", "theme_preference": "light", "reduced_motion": True,
                                                "default_landing_view": "/holdings", "avatar_initials": "ak", "investor_label": "Index fan"})
    assert r.status_code == 200
    me = client.get("/api/auth/me").json()["account"]
    assert (me["display_name"], me["theme_preference"], me["reduced_motion"], me["default_landing_view"], me["avatar_initials"], me["investor_label"]) == (
        "Asha K", "light", True, "/holdings", "AK", "Index fan")


def test_a_partial_update_changes_only_what_it_names(client, sender):
    sign_in(client, sender, display_name="Asha")
    client.patch("/api/auth/profile", json={"theme_preference": "system"})
    me = client.get("/api/auth/me").json()["account"]
    assert (me["display_name"], me["theme_preference"]) == ("Asha", "system")


def test_the_profile_needs_a_session(client):
    r = client.patch("/api/auth/profile", json={"display_name": "Nobody"})
    assert r.status_code == 401 and r.json()["detail"]["code"] == "not_signed_in"


@pytest.mark.parametrize("bad", [{"theme_preference": "neon"}, {"default_landing_view": "/admin"}, {"avatar_initials": "ABC"}, {"display_name": "x" * 41},
                                 {"reduced_motion": "yes"}])
def test_a_bad_profile_value_is_422_with_a_code(client, sender, bad):
    sign_in(client, sender)
    r = client.patch("/api/auth/profile", json=bad)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "invalid_profile"


@pytest.mark.parametrize("field", ["phone", "email", "id", "user_id", "created_at"])
def test_identity_fields_cannot_be_patched(client, sender, field):
    sign_in(client, sender)
    assert client.patch("/api/auth/profile", json={field: "x"}).status_code == 422


# ---- signing out -----------------------------------------------------------------------------------------------------

def test_logout_ends_the_session_clears_the_cookie_and_the_old_token_stays_dead(client, sender):
    sign_in(client, sender)
    token = client.cookies.get(COOKIE)
    r = client.post("/api/auth/logout")
    assert r.status_code == 204 and COOKIE in r.headers["set-cookie"] and ("Max-Age=0" in r.headers["set-cookie"] or "expires=" in r.headers["set-cookie"].lower())
    assert client.get("/api/auth/me").json()["signed_in"] is False
    client.cookies.set(COOKIE, token)  # replaying the stolen cookie does nothing
    assert client.get("/api/auth/me").json()["signed_in"] is False


def test_logout_without_a_session_is_still_204(client):
    assert client.post("/api/auth/logout").status_code == 204


# ---- the local ledger ------------------------------------------------------------------------------------------------

def test_the_first_account_inherits_the_local_ledger_and_the_second_starts_empty(client, sender, engine, session, id_factory, now):
    assert client.post("/trades", json=trade_body()).status_code == 201  # recorded while signed out, as the local user
    sign_in(client, sender)  # the first account takes over that user, so the trade is still there
    assert len(client.get("/trades").json()) == 1
    client.post("/api/auth/logout")
    client.cookies.clear()
    now.advance(minutes=5)
    sign_in(client, sender, "asha@gmail.com", "email")  # a second account: its own, empty ledger
    assert client.get("/trades").json() == []
    assert client.post("/trades", json=trade_body(quantity="3")).status_code == 201
    assert len(client.get("/trades").json()) == 1
    client.cookies.clear()  # signed out again: the local (first account's) ledger, unchanged
    mine = client.get("/trades").json()
    assert len(mine) == 1 and mine[0]["quantity"] == "10.000000"


def test_signing_out_and_back_in_returns_to_the_same_ledger(client, sender, now):
    sign_in(client, sender, "asha@gmail.com", "email")
    client.post("/trades", json=trade_body())
    client.post("/api/auth/logout")
    now.advance(minutes=5)
    sign_in(client, sender, "asha@gmail.com", "email")
    assert len(client.get("/trades").json()) == 1


def test_auth_required_closes_user_routes_but_not_sign_in_or_health(engine, session, id_factory, sender, now):
    c = TestClient(build(engine, id_factory, sender, now, auth_required=True))
    r = c.get("/trades")
    assert r.status_code == 401 and r.json()["detail"]["code"] == "not_signed_in"
    assert c.get("/health").status_code == 200
    assert c.get("/api/auth/me").json() == {"signed_in": False, "auth_required": True, "account": None}
    sign_in(c, sender)
    assert c.get("/trades").status_code == 200


def test_the_dependency_can_still_be_overridden_as_in_every_other_test(engine, session, id_factory, sender, now):
    from app.api.deps import get_current_user_id

    app = build(engine, id_factory, sender, now, auth_required=True)
    app.dependency_overrides[get_current_user_id] = lambda: USER_B
    assert TestClient(app).get("/trades").status_code == 200
