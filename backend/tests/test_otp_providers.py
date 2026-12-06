"""Feature 034: code delivery adapters, tested with fakes (no network, no real credentials)."""
import base64
import logging
import smtplib
import urllib.error
from urllib.parse import parse_qs

import pytest
from pydantic import SecretStr

from app.api.otp_wiring import build_sender
from app.config import Settings
from app.domain.auth import Channel, OtpDeliveryError
from app.providers.otp.console import ConsoleOtpSender
from app.providers.otp.live import LiveOtpSender
from app.providers.otp.smtp import SmtpEmailSender
from app.providers.otp.twilio_sms import TwilioSmsSender

CODE = "482913"
SECRET_WORDS = ("app-password-xyz", "auth-token-xyz")


# ---- console (the zero-cost local mode) ------------------------------------------------------------------------------

def test_the_console_sender_prints_the_code_for_the_developer_and_masks_who_it_is_for(caplog):
    sender = ConsoleOtpSender()
    with caplog.at_level(logging.WARNING, logger="alterfolio.otp"):
        sender.send(Channel.PHONE, "+919876543210", CODE)
        sender.send(Channel.EMAIL, "asha.k@gmail.com", CODE)
    text = caplog.text
    assert sender.dev_mode is True and CODE in text
    assert "+91 ******3210" in text and "a***@gmail.com" in text
    assert "9876543210" not in text and "asha.k" not in text


# ---- Gmail SMTP ------------------------------------------------------------------------------------------------------

class FakeSmtp:
    instances: list["FakeSmtp"] = []
    fail_on: str | None = None

    def __init__(self, host, port, timeout=None, **kw):
        self.host, self.port, self.timeout, self.calls, self.sent = host, port, timeout, [], []
        FakeSmtp.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def starttls(self, **kw):
        self.calls.append("starttls")

    def login(self, user, password):
        self.calls.append(("login", user, password))
        if FakeSmtp.fail_on == "login":
            raise smtplib.SMTPAuthenticationError(535, b"Username and Password not accepted app-password-xyz")

    def send_message(self, msg):
        self.calls.append("send")
        self.sent.append(msg)
        if FakeSmtp.fail_on == "send":
            raise smtplib.SMTPRecipientsRefused({})


@pytest.fixture(autouse=True)
def _reset_smtp():
    FakeSmtp.instances, FakeSmtp.fail_on = [], None


def smtp_sender(port=587):
    return SmtpEmailSender("smtp.gmail.com", port, "me@gmail.com", "app-password-xyz", "Alterfolio <me@gmail.com>", smtp_cls=FakeSmtp, smtp_ssl_cls=FakeSmtp)


def test_an_email_carries_the_code_the_expiry_and_goes_out_over_starttls():
    smtp_sender().send_email("asha@gmail.com", CODE)
    client = FakeSmtp.instances[0]
    assert (client.host, client.port, client.timeout) == ("smtp.gmail.com", 587, 10)
    assert client.calls == ["starttls", ("login", "me@gmail.com", "app-password-xyz"), "send"]
    msg = client.sent[0]
    assert msg["To"] == "asha@gmail.com" and msg["From"] == "Alterfolio <me@gmail.com>" and "Alterfolio" in msg["Subject"]
    body = msg.get_content()
    assert CODE in body and "10 minutes" in body and "app-password-xyz" not in body


def test_port_465_uses_implicit_tls_so_it_never_calls_starttls():
    smtp_sender(465).send_email("asha@gmail.com", CODE)
    assert "starttls" not in FakeSmtp.instances[0].calls


@pytest.mark.parametrize("stage", ["login", "send"])
def test_an_smtp_failure_becomes_a_fixed_message_that_leaks_nothing(stage):
    FakeSmtp.fail_on = stage
    with pytest.raises(OtpDeliveryError) as err:
        smtp_sender().send_email("asha@gmail.com", CODE)
    assert err.value.code == "delivery_failed"
    assert "app-password-xyz" not in str(err.value) and CODE not in str(err.value) and err.value.__cause__ is None


def test_a_network_error_is_a_delivery_failure_too():
    class Down(FakeSmtp):
        def __init__(self, *a, **kw):
            raise OSError("connection refused")

    with pytest.raises(OtpDeliveryError):
        SmtpEmailSender("h", 587, "u", "p", "f@x.com", smtp_cls=Down).send_email("asha@gmail.com", CODE)


def test_an_address_that_tries_to_add_a_header_is_refused():
    with pytest.raises(OtpDeliveryError):
        smtp_sender().send_email("asha@gmail.com\r\nBcc: victim@example.com", CODE)
    assert FakeSmtp.instances == [] or FakeSmtp.instances[0].sent == []


# ---- Twilio SMS ------------------------------------------------------------------------------------------------------

class FakeResponse:
    def __init__(self, status=201):
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeOpener:
    def __init__(self, response=None, raises=None):
        self.requests, self.timeouts, self.response, self.raises = [], [], response or FakeResponse(), raises

    def __call__(self, request, timeout=None):
        self.requests.append(request)
        self.timeouts.append(timeout)
        if self.raises:
            raise self.raises
        return self.response


def test_an_sms_posts_to_twilio_with_basic_auth_and_the_code_in_the_body():
    opener = FakeOpener()
    TwilioSmsSender("AC123", "auth-token-xyz", "+15005550006", opener=opener).send_sms("+919876543210", CODE)
    req = opener.requests[0]
    assert req.full_url == "https://api.twilio.com/2010-04-01/Accounts/AC123/Messages.json" and req.get_method() == "POST"
    assert req.get_header("Authorization") == "Basic " + base64.b64encode(b"AC123:auth-token-xyz").decode()
    form = parse_qs(req.data.decode())
    assert form["To"] == ["+919876543210"] and form["From"] == ["+15005550006"] and CODE in form["Body"][0] and "10 minutes" in form["Body"][0]
    assert opener.timeouts == [10]


@pytest.mark.parametrize("failure", [urllib.error.HTTPError("u", 401, "no", {}, None), urllib.error.URLError("down"), TimeoutError("slow")])
def test_a_twilio_failure_is_a_fixed_message(failure):
    with pytest.raises(OtpDeliveryError) as err:
        TwilioSmsSender("AC123", "auth-token-xyz", "+1500", opener=FakeOpener(raises=failure)).send_sms("+919876543210", CODE)
    assert err.value.code == "delivery_failed" and not any(w in str(err.value) for w in (*SECRET_WORDS, "AC123", CODE))


def test_a_non_success_status_is_a_delivery_failure():
    with pytest.raises(OtpDeliveryError):
        TwilioSmsSender("AC123", "t", "+1500", opener=FakeOpener(FakeResponse(500))).send_sms("+919876543210", CODE)


# ---- routing and wiring ----------------------------------------------------------------------------------------------

class Recorder:
    def __init__(self):
        self.calls = []

    def send_email(self, to, code):
        self.calls.append(("email", to, code))

    def send_sms(self, to, code):
        self.calls.append(("sms", to, code))


def test_the_live_sender_routes_by_channel_and_is_not_dev_mode():
    rec = Recorder()
    live = LiveOtpSender(email=rec, sms=rec)
    live.send(Channel.EMAIL, "a@gmail.com", CODE)
    live.send(Channel.PHONE, "+919876543210", CODE)
    assert rec.calls == [("email", "a@gmail.com", CODE), ("sms", "+919876543210", CODE)] and live.dev_mode is False


@pytest.mark.parametrize("channel,ident,live", [(Channel.EMAIL, "a@gmail.com", LiveOtpSender(email=None, sms=Recorder())),
                                                (Channel.PHONE, "+919876543210", LiveOtpSender(email=Recorder(), sms=None))])
def test_a_channel_with_no_credentials_says_so(channel, ident, live):
    with pytest.raises(OtpDeliveryError) as err:
        live.send(channel, ident, CODE)
    assert err.value.code == "channel_not_configured"


def test_the_default_setting_is_the_console_sender():
    assert isinstance(build_sender(Settings()), ConsoleOtpSender)


def test_live_mode_builds_only_the_channels_that_have_credentials():
    only_mail = build_sender(Settings(otp_provider="live", smtp_host="smtp.gmail.com", smtp_user="me@gmail.com",
                                      smtp_password=SecretStr("app-password-xyz"), smtp_from="me@gmail.com"))
    assert isinstance(only_mail, LiveOtpSender) and only_mail.dev_mode is False
    with pytest.raises(OtpDeliveryError):
        only_mail.send(Channel.PHONE, "+919876543210", CODE)
    nothing = build_sender(Settings(otp_provider="live"))
    with pytest.raises(OtpDeliveryError):
        nothing.send(Channel.EMAIL, "a@gmail.com", CODE)


def test_an_unknown_provider_name_is_refused_at_start_up():
    with pytest.raises(RuntimeError):
        build_sender(Settings(otp_provider="carrier-pigeon"))
