"""Feature 033: Zerodha Kite Connect (read-only). Written from the public Kite Connect v3 documentation and NOT yet confirmed against a
live account (Phase 0 spike): the trade fields, the `redirect_params` echo of `state`, and the trade-id match with the Console CSV
are all assumptions until the owner's own login proves them. Kite returns only TODAY's trades; there is no history endpoint.
"""

import hashlib
from collections.abc import Mapping
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode

from app.domain.enums import Exchange, TradeSide
from app.domain.secret import Secret
from app.domain.timezones import IST
from app.providers.broker.port import (
    BAD_CREDENTIALS, UNEXPECTED_RESPONSE, Authorise, BrokerFailure, BrokerInfo, BrokerSession, BrokerTrade, Credentials,
    GuideStep, HttpJson, TradesResult,
)

_LOGIN = "https://kite.zerodha.com/connect/login"
_API = "https://api.kite.trade"
_VERSION = {"X-Kite-Version": "3"}

INFO = BrokerInfo(
    code="zerodha", name="Zerodha (Kite Connect)", auth="redirect", fields=("api_key", "api_secret"), history_days=0,
    limit_text="Kite Connect returns only today's trades. Older trades still come from your Console tradebook file.",
    setup_text="Create a free personal app at developers.kite.trade and set its redirect address to the one shown below.",
    setup_url="https://developers.kite.trade/apps", daily_login=True,
    own_app_guide=(
        GuideStep("Open Kite Connect and sign in", "Sign up with any email if you have no developer account. It is free and separate from your trading login.",
                  url="https://developers.kite.trade/"),
        GuideStep("Create a Personal app", "Choose the free Personal type and use these values. The Zerodha Client ID must be the account you will log in with at the end. Leave Postback URL empty.",
                  url="https://developers.kite.trade/create",
                  copy=(("App name", "Alterfolio"), ("Redirect URL", "{redirect_uri}"),
                        ("Description", "Personal portfolio review. It reads my own trades only and never places orders."))),
        GuideStep("Copy the API key and secret", "Open your new app on the Kite page. The key is shown and the secret is revealed with a click. Paste both below. Alterfolio keeps them in memory only, never shows them again and forgets them when the server restarts."),
        GuideStep("Log in at Zerodha", "Click Authorise and log in on Zerodha's own page. If it says 'The user is not enabled for the app', the Client ID on your app is not the account you logged in with: edit the app or log in as that account. If it says the connect session expired, start again and finish within a few minutes."),
    ),
    history_url="https://console.zerodha.com/reports/tradebook",
    history_help="Kite returns only today's trades. For your full history, download the Tradebook once from Console (Reports, Tradebook, segment Equity, pick a date range), then upload the file on the Upload screen. Alterfolio never logs in to Console for you.",
)


def _text(row: Mapping, key: str) -> str:
    value = row.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(key)
    return value.strip()


def _decimal(row: Mapping, key: str) -> Decimal:
    value = row.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, Decimal)):
        raise ValueError(key)
    return Decimal(value)


def _instant(row: Mapping) -> datetime:
    text = _text(row, "fill_timestamp") if row.get("fill_timestamp") else _text(row, "exchange_timestamp")
    return datetime.strptime(text, "%Y-%m-%d %H:%M:%S").replace(tzinfo=IST).astimezone(timezone.utc)


class ZerodhaConnector:
    info = INFO

    def __init__(self, http: HttpJson) -> None:
        self._http = http

    def begin(self, creds: Credentials, redirect_uri: str, state: str) -> Authorise | BrokerFailure:
        if not creds.api_key or not creds.api_secret:
            return BrokerFailure.of(BAD_CREDENTIALS)
        query = urlencode({"v": "3", "api_key": creds.api_key, "redirect_params": urlencode({"state": state})})
        return Authorise("redirect", f"{_LOGIN}?{query}")  # the redirect address itself is registered in the Kite console

    def complete(self, creds: Credentials, params: Mapping[str, str]) -> BrokerSession | BrokerFailure:
        token = params.get("request_token", "")
        if params.get("status", "success") != "success" or not token:
            return BrokerFailure.of(BAD_CREDENTIALS)
        checksum = hashlib.sha256((creds.api_key + token + creds.api_secret.reveal()).encode()).hexdigest()
        body = self._http.post_form(f"{_API}/session/token", headers=_VERSION,
                                    data={"api_key": creds.api_key, "request_token": token, "checksum": checksum})
        if isinstance(body, BrokerFailure):
            return body
        access = (body.get("data") or {}).get("access_token") if isinstance(body, dict) else None
        if not isinstance(access, str) or not access:
            return BrokerFailure.of(UNEXPECTED_RESPONSE)
        return BrokerSession("zerodha", creds.api_key, Secret(access))

    def fetch_trades(self, session: BrokerSession, start: date, end: date) -> TradesResult | BrokerFailure:
        headers = {**_VERSION, "Authorization": f"token {session.api_key}:{session.token.reveal()}"}
        body = self._http.get(f"{_API}/trades", headers=headers)
        if isinstance(body, BrokerFailure):
            return body
        rows = body.get("data") if isinstance(body, dict) else None
        if not isinstance(rows, list):
            return BrokerFailure.of(UNEXPECTED_RESPONSE)
        trades: list[BrokerTrade] = []
        ignored = 0
        try:
            for row in rows:
                exchange = row.get("exchange")
                if exchange not in ("NSE", "BSE"):
                    ignored += 1  # futures, options, currency and commodity trades are outside this app
                    continue
                side = {"BUY": TradeSide.BUY, "SELL": TradeSide.SELL}[_text(row, "transaction_type")]
                isin = row.get("isin")
                trades.append(BrokerTrade(
                    symbol=_text(row, "tradingsymbol"), exchange=Exchange(exchange), side=side,
                    isin=isin if isinstance(isin, str) and isin else None, quantity=_decimal(row, "quantity"),
                    price=_decimal(row, "average_price"), timestamp=_instant(row), trade_id=str(_text(row, "trade_id")),
                    order_id=str(_text(row, "order_id")),
                ))
        except (ValueError, KeyError, TypeError, InvalidOperation, AttributeError):
            return BrokerFailure.of(UNEXPECTED_RESPONSE)  # a row we cannot read is a stop, never a skip or a guess
        # Today only: the range is not claimed as covered, so the gap display never invents a clean history.
        return TradesResult(tuple(trades), None, None, ignored)
