"""Feature 033: the broker connection port. Stdlib and `app.domain` only; every broker's HTTP and wording lives in its adapter.

READ-ONLY by design: a connector can log in and read trades. There is no method to place, change or cancel an order, and a
test keeps it that way. Failures come back as values (`BrokerFailure`), never as exceptions, with fixed text that never holds a
key, secret, token or response body. To add a broker: write one adapter module in this package that satisfies `BrokerConnector`
and list it in `registry.py`. Nothing else changes.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal, Protocol

from app.domain.enums import Exchange, TradeSide
from app.domain.secret import Secret

# Stable failure codes (the API maps them to HTTP statuses; the text is fixed per code, see `BrokerFailure.text_for`).
BAD_CREDENTIALS = "bad_credentials"  # the broker refused the key, secret or request token
TOKEN_EXPIRED = "token_expired"  # the daily login lapsed: authorise again
RATE_LIMITED = "rate_limited"
UNAVAILABLE = "unavailable"  # the broker did not answer
UNEXPECTED_RESPONSE = "unexpected_response"  # an answer the adapter cannot read: never guessed at
REJECTED = "rejected"  # any other refusal

_TEXT = {
    BAD_CREDENTIALS: "The broker did not accept these details. Check the key, the secret and the redirect address, then try again.",
    TOKEN_EXPIRED: "The broker login has expired. Authorise again.",
    RATE_LIMITED: "The broker asked us to slow down. Try again in a minute.",
    UNAVAILABLE: "The broker did not answer. Try again shortly.",
    UNEXPECTED_RESPONSE: "The broker sent an answer this app cannot read, so nothing was imported.",
    REJECTED: "The broker refused the request.",
}


@dataclass(frozen=True)
class BrokerFailure:
    code: str
    message: str

    @staticmethod
    def of(code: str) -> "BrokerFailure":
        return BrokerFailure(code, _TEXT[code])


@dataclass(frozen=True)
class GuideStep:
    """One step of the 'use your own app' guide, in words. `copy` holds (label, value) pairs the user copies; a value may contain `{redirect_uri}`."""

    title: str
    body: str
    url: str | None = None
    copy: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class BrokerInfo:
    """What the connect dialog needs to say, in words: how to connect, what to enter, and exactly what this broker can fetch."""

    code: str  # lower case, stable: 'zerodha'
    name: str
    auth: Literal["redirect", "paste"]  # redirect: the broker's own login page; paste: the user pastes a token
    fields: tuple[str, ...]  # what step 2 asks for: 'api_key', 'api_secret' or 'access_token'
    history_days: int  # how far back one sync can ask; 0 = today only
    limit_text: str  # the honest limit, shown before connecting
    setup_text: str  # the one-time setup at the broker
    setup_url: str | None = None
    history_url: str | None = None  # where the user downloads older trades by hand, when the API only returns today
    history_help: str | None = None  # the steps, in words
    own_app_guide: tuple[GuideStep, ...] = ()  # how a user makes their own app at this broker; empty = the server's app is the only way
    daily_login: bool = False  # the login ends every morning (see `domain/broker_login.py`), so a reconnect is a daily step


@dataclass(frozen=True)
class Credentials:
    api_key: str
    api_secret: Secret


@dataclass(frozen=True)
class Authorise:
    kind: Literal["redirect", "paste"]
    url: str | None  # where the user goes: the broker login (redirect) or the page that makes a token (paste)


@dataclass(frozen=True)
class BrokerSession:
    broker: str
    api_key: str
    token: Secret


@dataclass(frozen=True)
class BrokerTrade:
    """One executed trade as the broker reports it. `isin` is None when the broker does not say; the service never guesses it."""

    symbol: str
    exchange: Exchange
    isin: str | None
    side: TradeSide
    quantity: Decimal
    price: Decimal
    timestamp: datetime  # aware UTC
    trade_id: str
    order_id: str


@dataclass(frozen=True)
class TradesResult:
    trades: tuple[BrokerTrade, ...]
    covered_from: date | None  # set only when the broker answered for the whole range, so empty days count as covered
    covered_to: date | None
    ignored: int = 0  # trades outside NSE/BSE equity that were left out
    notes: tuple[str, ...] = field(default_factory=tuple)


class HttpJson(Protocol):
    """The only way an adapter talks to the network. Numbers in the JSON arrive as `Decimal`, never `float`."""

    def get(self, url: str, *, headers: Mapping[str, str], params: Mapping[str, str] | None = None) -> Any | BrokerFailure: ...

    def post_form(self, url: str, *, headers: Mapping[str, str], data: Mapping[str, str]) -> Any | BrokerFailure: ...


class BrokerConnector(Protocol):
    info: BrokerInfo

    def begin(self, creds: Credentials, redirect_uri: str, state: str) -> Authorise | BrokerFailure:
        """Where to send the user to authorise. `state` is echoed back on the redirect where the broker supports it."""

    def complete(self, creds: Credentials, params: Mapping[str, str]) -> BrokerSession | BrokerFailure:
        """Turn what came back (the redirect's query, or `{'access_token': ...}` for a pasted token) into a session."""

    def fetch_trades(self, session: BrokerSession, start: date, end: date) -> TradesResult | BrokerFailure:
        """Executed trades from `start` to `end` (IST dates), as far back as the broker allows."""
