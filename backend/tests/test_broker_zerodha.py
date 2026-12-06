"""Feature 033: the Zerodha adapter against recorded-shape responses (httpx.MockTransport; no network). The response shapes follow the public
Kite Connect v3 docs and are NOT yet confirmed against a live account (Phase 0 spike)."""

import hashlib
import json
from datetime import date, datetime, timezone
from decimal import Decimal
from urllib.parse import parse_qs, urlparse

import httpx

from app.domain.enums import Exchange, TradeSide
from app.domain.secret import Secret
from app.providers.broker.http import BrokerHttp
from app.providers.broker.port import (
    BAD_CREDENTIALS, RATE_LIMITED, TOKEN_EXPIRED, UNAVAILABLE, UNEXPECTED_RESPONSE, BrokerFailure, BrokerSession, Credentials,
)
from app.providers.broker.zerodha import ZerodhaConnector

CREDS = Credentials("kitekey", Secret("kite-secret-value"))
SESSION = BrokerSession("zerodha", "kitekey", Secret("access-token-value"))
TODAY = date(2026, 12, 4)

TRADES = """{"status":"success","data":[
 {"trade_id":"10000001","order_id":"220000000000001","exchange":"NSE","tradingsymbol":"INFY","instrument_token":408065,
  "product":"CNC","average_price":1450.5,"quantity":10,"exchange_order_id":"x","transaction_type":"BUY",
  "fill_timestamp":"2026-12-04 09:18:57","order_timestamp":"09:18:57","exchange_timestamp":"2026-12-04 09:18:57"},
 {"trade_id":"10000002","order_id":"220000000000002","exchange":"BSE","tradingsymbol":"TCS","average_price":3500,"quantity":4,
  "transaction_type":"SELL","fill_timestamp":"2026-12-04 10:00:00"},
 {"trade_id":"10000003","order_id":"220000000000003","exchange":"NFO","tradingsymbol":"NIFTY26DECFUT","average_price":24000.05,
  "quantity":75,"transaction_type":"BUY","fill_timestamp":"2026-12-04 10:05:00"}]}"""


def connector(handler):
    return ZerodhaConnector(BrokerHttp(transport=httpx.MockTransport(handler)))


def test_begin_builds_the_kite_login_address_with_state():
    step = connector(lambda r: httpx.Response(500)).begin(CREDS, "http://127.0.0.1:8000/brokers/zerodha/callback", "st-1")
    url = urlparse(step.url)
    assert step.kind == "redirect" and url.netloc == "kite.zerodha.com" and url.path == "/connect/login"
    q = parse_qs(url.query)
    assert q["api_key"] == ["kitekey"] and q["v"] == ["3"] and parse_qs(q["redirect_params"][0]) == {"state": ["st-1"]}
    assert "kite-secret-value" not in step.url


def test_begin_refuses_missing_credentials():
    assert connector(lambda r: httpx.Response(500)).begin(Credentials("", Secret("")), "u", "s") == BrokerFailure.of(BAD_CREDENTIALS)


def test_complete_sends_the_documented_checksum_and_keeps_only_the_access_token():
    seen = {}

    def handler(request):
        seen["form"] = parse_qs(request.content.decode())
        seen["version"] = request.headers["X-Kite-Version"]
        return httpx.Response(200, json={"status": "success", "data": {"access_token": "AT123", "public_token": "pt"}})

    session = connector(handler).complete(CREDS, {"request_token": "rt1", "status": "success"})
    expected = hashlib.sha256(b"kitekeyrt1kite-secret-value").hexdigest()
    assert seen["form"] == {"api_key": ["kitekey"], "request_token": ["rt1"], "checksum": [expected]} and seen["version"] == "3"
    assert session.token.reveal() == "AT123" and "AT123" not in repr(session) and "kite-secret-value" not in repr(session)


def test_complete_without_a_request_token_or_after_a_cancelled_login_is_refused():
    c = connector(lambda r: httpx.Response(500))
    assert c.complete(CREDS, {}) == BrokerFailure.of(BAD_CREDENTIALS)
    assert c.complete(CREDS, {"status": "cancelled", "request_token": "x"}) == BrokerFailure.of(BAD_CREDENTIALS)


def test_complete_with_an_unreadable_answer_is_a_stop():
    c = connector(lambda r: httpx.Response(200, json={"status": "success", "data": {}}))
    assert c.complete(CREDS, {"request_token": "rt"}) == BrokerFailure.of(UNEXPECTED_RESPONSE)


def test_trades_are_exact_decimals_in_utc_and_non_equity_is_counted_not_stored():
    def handler(request):
        assert request.headers["Authorization"] == "token kitekey:access-token-value" and request.headers["X-Kite-Version"] == "3"
        return httpx.Response(200, text=TRADES)

    out = connector(handler).fetch_trades(SESSION, TODAY, TODAY)
    assert out.ignored == 1 and (out.covered_from, out.covered_to) == (None, None)  # today only: no claim of covered history
    first, second = out.trades
    assert (first.symbol, first.exchange, first.side, first.isin) == ("INFY", Exchange.NSE, TradeSide.BUY, None)
    assert first.price == Decimal("1450.5") and str(first.price) == "1450.5" and first.quantity == Decimal(10)
    assert first.timestamp == datetime(2026, 12, 4, 3, 48, 57, tzinfo=timezone.utc)  # 09:18:57 IST
    assert (second.exchange, second.side, second.price, second.trade_id) == (Exchange.BSE, TradeSide.SELL, Decimal(3500), "10000002")


def test_a_row_that_cannot_be_read_stops_the_sync_instead_of_being_skipped():
    bad = json.dumps({"data": [{"trade_id": "1", "order_id": "2", "exchange": "NSE", "tradingsymbol": "INFY",
                                "average_price": "abc", "quantity": 1, "transaction_type": "BUY", "fill_timestamp": "2026-12-04 09:00:00"}]})
    assert connector(lambda r: httpx.Response(200, text=bad)).fetch_trades(SESSION, TODAY, TODAY) == BrokerFailure.of(UNEXPECTED_RESPONSE)
    assert connector(lambda r: httpx.Response(200, text="not json")).fetch_trades(SESSION, TODAY, TODAY) == BrokerFailure.of(UNEXPECTED_RESPONSE)


def test_http_failures_map_to_fixed_codes_that_never_echo_the_request():
    for status, code in ((403, TOKEN_EXPIRED), (429, RATE_LIMITED), (503, UNAVAILABLE), (400, BAD_CREDENTIALS)):
        out = connector(lambda r, s=status: httpx.Response(s, text="secret-body-token")).fetch_trades(SESSION, TODAY, TODAY)
        assert out == BrokerFailure.of(code)
        assert "secret-body-token" not in out.message and "access-token-value" not in out.message


def test_a_network_error_is_unavailable():
    def boom(request):
        raise httpx.ConnectError("down")

    assert connector(boom).fetch_trades(SESSION, TODAY, TODAY) == BrokerFailure.of(UNAVAILABLE)


def test_the_history_step_points_at_consoles_tradebook_and_says_nothing_logs_in_for_you():
    from app.providers.broker.zerodha import INFO
    assert INFO.history_url == "https://console.zerodha.com/reports/tradebook"
    assert "never logs in to Console" in INFO.history_help and "Upload" in INFO.history_help
