"""Feature 033: connect a broker and sync its trades into the ledger, instead of uploading a file.

Flow: `connect` (key and secret, kept in memory) -> the user authorises on the broker's own page -> `complete` (state check, token
kept in memory) -> `sync` (fetch, map, `TradebookImportService.import_parsed`). A sync is an ordinary import batch, deduped by
`(user, broker, exchange, trade id)`, so syncing twice or overlapping a CSV never double counts a trade the ids agree on.

Nothing is guessed. A trade whose ISIN the broker did not give is looked up only in the user's OWN earlier trades; if that is
missing or ambiguous it is rejected as `isin_unresolved` and counted, never stored under a made-up identity.
"""

import hashlib
import re
import secrets
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import UUID

from app.domain import limits
from app.domain.broker_login import daily_login_lapsed
from app.domain.numeric import MAX_AMOUNT, SCALE
from app.domain.secret import Secret
from app.domain.timezones import IST
from app.providers.broker.port import (
    TOKEN_EXPIRED, Authorise, BrokerConnector, BrokerFailure, BrokerInfo, BrokerTrade, Credentials,
)
from app.repositories.trade_repository import TradeRepository
from app.services.broker_sessions import BrokerSessions, SyncSummary
from app.services.import_coverage import DateRange
from app.services.tradebook_import import ImportResult, TradebookImportService
from app.services.tradebook_parser import ParsedTradeRow, ParseResult, RowRejection

ISIN_UNRESOLVED = "isin_unresolved"
INVALID_TRADE = "invalid_trade"
_ISIN = re.compile(r"[A-Z0-9]{12}")


class BrokerSyncError(Exception):
    """A step could not be done. `code` is stable and the message is fixed text; neither holds a key, secret or token."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(message)


@dataclass(frozen=True)
class BrokerStatus:
    info: BrokerInfo
    configured: bool  # this server holds the app's own key and secret for the broker (or the broker needs none)
    connected: bool
    connected_at: datetime | None
    last_sync: SyncSummary | None
    reconnect: str | None = None  # 'expired' (a broker call said so) or 'daily' (a daily login past its reset); None = nothing to do


@dataclass(frozen=True)
class SyncResult:
    imported: ImportResult
    ignored: int
    notes: tuple[str, ...]
    covered: DateRange | None


class BrokerSyncService:
    def __init__(
        self,
        connectors: Mapping[str, BrokerConnector],
        apps: Mapping[str, Credentials],
        store: BrokerSessions,
        importer: TradebookImportService,
        trades: TradeRepository,
        *,
        clock: Callable[[], datetime],
        state_factory: Callable[[], str] = lambda: secrets.token_urlsafe(24),
    ) -> None:
        self._connectors = connectors
        self._apps = apps  # Alterfolio's OWN registered app per broker, from server settings: the user never types a key
        self._store = store
        self._importer = importer
        self._trades = trades
        self._clock = clock
        self._new_state = state_factory

    # ---- catalogue and status ------------------------------------------------------------------------------------

    def catalogue(self) -> list[BrokerInfo]:
        return [c.info for c in self._connectors.values()]

    def status(self, *, user_id: UUID) -> list[BrokerStatus]:
        out = []
        for c in self._connectors.values():
            at = self._store.connected_at(user_id, c.info.code)
            configured = c.info.auth == "paste" or c.info.code in self._apps
            out.append(BrokerStatus(c.info, configured, at is not None, at, self._store.last_sync(user_id, c.info.code),
                                    self._reconnect(user_id, c.info, at)))
        return out

    def _reconnect(self, user_id: UUID, info: BrokerInfo, connected_at: datetime | None) -> str | None:
        if self._store.lapsed_at(user_id, info.code) is not None:
            return "expired"
        if info.daily_login and connected_at is not None and daily_login_lapsed(connected_at, self._clock()):
            return "daily"
        return None

    # ---- connect, authorise ----------------------------------------------------------------------------------------

    def connect(self, *, user_id: UUID, code: str, redirect_uri: str, own_app: Credentials | None = None) -> Authorise:
        """Step 2: start the broker's own login. Whose app: the one the user just gave (their own, from the guide), else the one this login
        already holds (so Reconnect needs no typing), else this server's registered app. Keys and secrets stay in memory."""
        connector = self._connector(code)
        creds = own_app or self._store.credentials(user_id, code) or self._apps.get(code)
        if creds is None:
            raise BrokerSyncError("not_configured", "No app is set up for this broker yet. Follow the guide to use your own, or see docs/broker-app-registration.md to register the server's.")
        state = self._new_state()
        step = connector.begin(creds, redirect_uri, state)
        if isinstance(step, BrokerFailure):
            raise BrokerSyncError(step.code, step.message)
        self._store.begin(user_id, code, creds, state, self._clock())
        return step

    def complete(self, *, user_id: UUID, code: str, params: Mapping[str, str]) -> BrokerStatus:
        """The broker redirected back (or a token was pasted). When the broker echoes `state` it must match the one we issued."""
        connector = self._connector(code)
        creds = self._store.credentials(user_id, code)  # the app this login started with: the user's own or the server's
        pending = self._store.pending_state(user_id, code, self._clock())
        if creds is None or pending is None:
            raise BrokerSyncError("not_started", "Start from step 2: enter your details, then authorise.")
        echoed = params.get("state")
        if echoed is not None and not secrets.compare_digest(echoed, pending):
            raise BrokerSyncError("state_mismatch", "This login did not start here. Start again from step 2.")
        session = connector.complete(creds, params)
        if isinstance(session, BrokerFailure):
            raise BrokerSyncError(session.code, session.message)
        self._store.connect(user_id, code, session, self._clock())
        return next(s for s in self.status(user_id=user_id) if s.info.code == code)

    def paste_token(self, *, user_id: UUID, code: str, token: Secret) -> BrokerStatus:
        """For brokers whose login is a token the user makes themselves (no redirect)."""
        connector = self._connector(code)
        if connector.info.auth != "paste":
            raise BrokerSyncError("not_a_token_broker", "This broker logs in on its own page.")
        creds = Credentials("", Secret(""))
        session = connector.complete(creds, {"access_token": token.reveal()})
        if isinstance(session, BrokerFailure):
            raise BrokerSyncError(session.code, session.message)
        self._store.begin(user_id, code, creds, "", self._clock())
        self._store.connect(user_id, code, session, self._clock())
        return next(s for s in self.status(user_id=user_id) if s.info.code == code)

    def disconnect(self, *, user_id: UUID, code: str) -> None:
        self._connector(code)
        self._store.forget(user_id, code)

    # ---- sync --------------------------------------------------------------------------------------------------------

    def sync(self, *, user_id: UUID, code: str) -> SyncResult:
        connector = self._connector(code)
        session = self._store.session(user_id, code)
        if session is None:
            raise BrokerSyncError("not_connected", "Connect and authorise this broker first.")
        today = self._clock().astimezone(IST).date()
        start = today - timedelta(days=connector.info.history_days)
        fetched = connector.fetch_trades(session, start, today)
        if isinstance(fetched, BrokerFailure):
            if fetched.code == TOKEN_EXPIRED:
                self._store.drop_session(user_id, code, self._clock())  # the key and secret stay: authorising again is one step
            raise BrokerSyncError(fetched.code, fetched.message)
        broker = connector.info.code.upper()
        rows, rejections = self._rows(user_id, broker, fetched.trades)
        parsed = ParseResult(total_rows=len(fetched.trades), rows=tuple(rows), rejections=tuple(rejections))
        covered = DateRange(fetched.covered_from, fetched.covered_to) if fetched.covered_from and fetched.covered_to else None
        result = self._importer.import_parsed(
            user_id=user_id, file_name=f"{connector.info.name} sync {today.isoformat()}"[: limits.MAX_IMPORT_FILE_NAME_LENGTH],
            file_sha256=_fingerprint(fetched.trades), parsed=parsed, covered=covered,
        )
        self._store.record_sync(user_id, code, SyncSummary(
            self._clock(), result.imported, result.duplicates, result.rejected_total, fetched.ignored))
        return SyncResult(result, fetched.ignored, fetched.notes, covered)

    # ---- mapping -------------------------------------------------------------------------------------------------------

    def _connector(self, code: str) -> BrokerConnector:
        connector = self._connectors.get(code)
        if connector is None:
            raise BrokerSyncError("unknown_broker", "This broker is not supported.")
        return connector

    def _rows(self, user_id: UUID, broker: str, trades: tuple[BrokerTrade, ...]) -> tuple[list[ParsedTradeRow], list[RowRejection]]:
        rows: list[ParsedTradeRow] = []
        rejections: list[RowRejection] = []
        for line, t in enumerate(trades, start=1):
            problem = _problem(t)
            if problem:
                rejections.append(RowRejection(line, INVALID_TRADE, problem))
                continue
            isin = t.isin if t.isin and _ISIN.fullmatch(t.isin) else None
            if t.isin and isin is None:
                rejections.append(RowRejection(line, INVALID_TRADE, f"the broker's ISIN for {t.symbol} is not 12 letters and digits"))
                continue
            isin = isin or self._trades.isin_for_listing(user_id=user_id, symbol=t.symbol, exchange=t.exchange)
            if isin is None:
                rejections.append(RowRejection(
                    line, ISIN_UNRESOLVED,
                    f"{t.symbol} has no ISIN from the broker and none in your earlier trades; upload that tradebook once to link it"))
                continue
            rows.append(ParsedTradeRow(
                line=line, symbol=t.symbol, isin=isin, exchange=t.exchange, side=t.side, quantity=t.quantity,
                price_per_unit=t.price, trade_timestamp=t.timestamp, broker_trade_id=t.trade_id, order_id=t.order_id,
                broker=broker,
            ))
        return rows, rejections


def _scale_ok(d: Decimal) -> bool:
    exponent = d.as_tuple().exponent
    return isinstance(exponent, int) and exponent >= -SCALE


def _problem(t: BrokerTrade) -> str | None:
    """The same bounds a CSV row meets (positive, at most 6 decimals, under the amount cap, bounded text, supported instant)."""
    if t.quantity <= 0 or t.price <= 0:
        return f"{t.symbol}: quantity and price must be greater than zero"
    if not (_scale_ok(t.quantity) and _scale_ok(t.price)) or t.quantity * t.price >= MAX_AMOUNT:
        return f"{t.symbol}: quantity or price is outside the supported range"
    if len(t.symbol) > limits.MAX_SYMBOL_LENGTH or len(t.trade_id) > limits.MAX_BROKER_TRADE_ID_LENGTH or len(t.order_id) > limits.MAX_ORDER_ID_LENGTH:
        return f"{t.symbol}: a text field is too long"
    if "\x00" in (t.symbol + t.trade_id + t.order_id):
        return f"{t.symbol}: a text field holds a NUL character"
    if not limits.MIN_TRADE_TIMESTAMP <= t.timestamp <= limits.MAX_TRADE_TIMESTAMP:
        return f"{t.symbol}: the trade time is outside the supported window"
    return None


def _fingerprint(trades: tuple[BrokerTrade, ...]) -> str:
    """A stable hash of what the broker reported, so an unchanged re-sync replaces its own earlier rejected-row count."""
    lines = sorted(f"{t.trade_id}|{t.exchange.value}|{t.symbol}|{t.side.value}|{t.quantity}|{t.price}|{t.timestamp.isoformat()}" for t in trades)
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()
