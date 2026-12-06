"""Feature 033: `import_parsed` stores rows for any broker. A broker sync hands in already-parsed trades; the row names its broker."""

from datetime import datetime, timezone
from decimal import Decimal
from itertools import count
from uuid import UUID

from analysis_helpers import NOW, TRADED_ISIN
from conftest import USER_A, USER_B, make_engine
from sqlalchemy.orm import Session

from app.domain.enums import Exchange, TradeSide
from app.repositories.trade_repository import TradeRepository
from app.repositories.user_repository import UserRepository
from app.services.tradebook_import import TradebookImportService
from app.services.tradebook_parser import ParsedTradeRow, ParseResult


def row(line, tid, side=TradeSide.BUY, qty="10", day=2, broker="UPSTOX"):
    return ParsedTradeRow(
        line=line, symbol="TEST1", isin=TRADED_ISIN, exchange=Exchange.NSE, side=side, quantity=Decimal(qty),
        price_per_unit=Decimal("100"), trade_timestamp=datetime(2026, 3, day, 4, 0, tzinfo=timezone.utc),
        broker_trade_id=tid, order_id=f"O-{tid}", broker=broker,
    )


def parsed(*rows):
    return ParseResult(total_rows=len(rows), rows=tuple(rows), rejections=())


def run(*syncs):
    ids = count(1)
    with Session(make_engine()) as session:
        for u in (USER_A, USER_B):
            UserRepository(session).ensure(u)
        session.commit()
        svc = TradebookImportService.for_session(session, clock=lambda: NOW, id_factory=lambda: UUID(int=next(ids) + 0x2000))
        results = [svc.import_parsed(user_id=USER_A, file_name="UPSTOX sync", file_sha256="a" * 64, parsed=p) for p in syncs]
        stored = TradeRepository(session).list_effective(user_id=USER_A)
        return results, sorted((t.broker, t.broker_trade_id, t.side.value) for t in stored), svc, session


def test_text_trade_ids_are_stored_under_the_rows_own_broker():
    results, stored, _, _ = run(parsed(row(1, "T-b", TradeSide.SELL, "10", 9), row(2, "T-a"), row(3, "17", day=3)))
    assert (results[0].imported, results[0].duplicates, results[0].rejected_total) == (3, 0, 0)
    assert stored == [("UPSTOX", "17", "BUY"), ("UPSTOX", "T-a", "BUY"), ("UPSTOX", "T-b", "SELL")]


def test_syncing_the_same_trades_twice_is_idempotent():
    p = parsed(row(1, "T-a"), row(2, "T-b", TradeSide.SELL, "10", 9))
    results, stored, _, _ = run(p, p)
    assert results[0].imported == 2 and results[1].imported == 0 and results[1].duplicates == 2
    assert len(stored) == 2


def test_the_same_trade_id_at_two_brokers_is_two_trades():
    results, stored, _, _ = run(parsed(row(1, "5", broker="UPSTOX"), row(2, "5", broker="FYERS")))
    assert results[0].imported == 2
    assert stored == [("FYERS", "5", "BUY"), ("UPSTOX", "5", "BUY")]


def test_a_sync_records_the_range_it_covered_for_the_gap_display():
    _, _, svc, _ = run(parsed(row(1, "T-a", day=2), row(2, "T-b", day=9)))
    status = svc.status(user_id=USER_A)
    assert [(c.start.isoformat(), c.end.isoformat()) for c in status.coverage] == [("2026-03-02", "2026-03-09")]


def test_another_users_sync_is_not_visible():
    _, _, svc, _ = run(parsed(row(1, "T-a")))
    assert svc.status(user_id=USER_B).batches == ()
