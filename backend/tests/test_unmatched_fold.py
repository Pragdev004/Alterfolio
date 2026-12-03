"""Feature 016 step 2: tolerant fold, content-based order, new-shortfall-only strictness for manual trades."""

import itertools
import random
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D
from uuid import UUID, uuid4

import pytest

from app.domain.enums import AssetType, Exchange, MarketSession, TradeSide, TradeSource
from app.domain.instrument import Instrument
from app.repositories.trade_repository import TradeRepository
from app.services.errors import OversellError
from app.services.holdings import LedgerEntry, canonical_order, fold_ledger, unmatched_by_group
from app.services.ledger import LedgerService, TradeInput
from tests.conftest import T0, USER_A, make_batch, trade_fields

ISIN, OTHER = "ZZ0AAAA00001", "ZZ0BBBB00001"
BASE = datetime(2025, 3, 3, 4, 0, tzinfo=timezone.utc)


def e(side, qty, price, minutes, *, isin=ISIN, exchange=Exchange.NSE, bid=None, recorded=0, symbol="AAA"):
    when = BASE + timedelta(minutes=minutes)
    return LedgerEntry(
        id=UUID(int=random.Random(f"{side}{qty}{minutes}{isin}{exchange}{bid}{recorded}").getrandbits(120)),
        instrument=Instrument(symbol, exchange), side=side, quantity=D(qty), price_per_unit=D(price), brokerage_fee=D(0),
        taxes=D(0), trade_timestamp=when, recorded_at=BASE + timedelta(days=1, minutes=recorded), isin=isin, broker_trade_id=bid)


B, S = TradeSide.BUY, TradeSide.SELL


def test_strict_is_still_the_default():
    with pytest.raises(OversellError):
        fold_ledger([e(B, 10, 100, 0), e(S, 20, 110, 5)])


def test_unmatched_sell_is_tolerated_flagged_and_never_negative():
    summary = fold_ledger([e(B, 10, 100, 0), e(S, 20, 110, 5)], strict=False)
    assert summary.holdings == []
    (r,) = summary.realized
    assert r.unmatched_quantity == D(10) and r.realized_pnl is None
    assert r.cost_of_sold == D(1000) and r.net_sale_proceeds == D(1100)  # the matched half only


def test_sell_with_no_buys_at_all_has_no_cost_or_pnl():
    (r,) = fold_ledger([e(S, 5, 110, 5)], strict=False).realized
    assert (r.unmatched_quantity, r.realized_pnl, r.cost_of_sold, r.net_sale_proceeds) == (D(5), None, D(0), D(0))


def test_a_later_buy_never_funds_an_earlier_sell():
    summary = fold_ledger([e(S, 5, 110, 0), e(B, 5, 100, 10)], strict=False)
    assert [(h.quantity, h.invested_amount) for h in summary.holdings] == [(D(5), D(500))]
    assert summary.realized[0].unmatched_quantity == D(5)


def test_unmatched_in_one_isin_leaves_another_untouched():
    entries = [e(S, 5, 110, 0), e(B, 4, 50, 1, isin=OTHER, symbol="BBB"), e(S, 1, 60, 2, isin=OTHER, symbol="BBB")]
    summary = fold_ledger(entries, strict=False)
    by = {r.key.isin: r for r in summary.realized}
    assert by[ISIN].realized_pnl is None and by[OTHER].realized_pnl == D(10)
    assert [(h.key.isin, h.quantity) for h in summary.holdings] == [(OTHER, D(3))]


def test_unmatched_by_group_reports_the_first_unmatched_sell():
    first, second = e(S, 5, 110, 0), e(S, 2, 110, 1)
    ((qty, over),) = unmatched_by_group([second, first]).values()
    assert qty == D(7) and over.entry_id == first.id and over.held == D(0)


def test_matched_sell_has_a_pnl_as_before():
    (r,) = fold_ledger([e(B, 10, 100, 0), e(S, 4, 110, 5)], strict=False).realized
    assert r.realized_pnl == D(40) and r.unmatched_quantity == D(0)


def test_owner_repro_newest_file_first_is_clean_once_every_file_is_stored():
    # buy 10 NSE, buy 10 BSE, sell 20 BSE: same ISIN, folded together whatever the upload order
    entries = [e(B, 10, 100, 0, exchange=Exchange.NSE, bid="1"), e(B, 10, 100, 1, exchange=Exchange.BSE, bid="2"),
               e(S, 20, 105, 2, exchange=Exchange.BSE, bid="3")]
    for perm in itertools.permutations(entries):
        summary = fold_ledger(list(perm), strict=False)
        assert summary.holdings == [] and summary.realized[0].unmatched_quantity == D(0)
        assert summary.realized[0].realized_pnl == D(100)


def test_same_instant_order_is_content_based_not_upload_based():
    rows = [e(B, 3, 10, 0, bid="900", recorded=i) for i in (0, 1)] + [e(B, 4, 10, 0, bid="20", recorded=5),
            e(B, 2, 10, 0, exchange=Exchange.BSE, bid="5", recorded=9), e(S, 1, 12, 0, bid="7", recorded=2)]
    reference = [(x.side, x.instrument.exchange, x.broker_trade_id) for x in canonical_order(rows)]
    for _ in range(25):
        shuffled = rows[:]
        random.Random(_).shuffle(shuffled)
        assert [(x.side, x.instrument.exchange, x.broker_trade_id) for x in canonical_order(shuffled)] == reference
    assert reference[-1][0] is S  # buy before sell at one instant
    buys = [r for r in reference if r[0] is B]
    assert [(r[1], r[2]) for r in buys] == [(Exchange.BSE, "5"), (Exchange.NSE, "20"), (Exchange.NSE, "900"), (Exchange.NSE, "900")]


def test_imported_rows_sort_before_manual_rows_at_one_instant():
    manual = e(B, 1, 10, 0, bid=None)
    imported = e(B, 1, 10, 0, bid="1")
    assert canonical_order([manual, imported])[0] is imported


# ---- manual trades judge only NEW shortfall ------------------------------------------------------------------------------

@pytest.fixture
def svc(session, clock, id_factory):
    return LedgerService(TradeRepository(session), clock=clock, id_factory=id_factory)


def stored_sell(session, qty, hours):
    return TradeRepository(session).add(user_id=USER_A, id=uuid4(), **trade_fields(
        isin=ISIN, side=TradeSide.SELL, quantity=D(qty), trade_timestamp=T0 + timedelta(hours=hours),
        broker="ZERODHA", broker_trade_id=str(1000 + hours), source=TradeSource.IMPORT, charges_provided=False,
        import_batch_id=make_batch(session).id))


def manual(side, qty, hours):
    return TradeInput(symbol="RELIANCE", name="Reliance", asset_type=AssetType.STOCK, exchange=Exchange.NSE, side=side,
                      quantity=D(qty), price_per_unit=D(100), trade_timestamp=T0 + timedelta(hours=hours),
                      market_session=MarketSession.REGULAR, isin=ISIN)


def test_an_old_unmatched_import_does_not_block_new_valid_manual_trades(session, svc):
    stored_sell(session, 5, 1)  # unmatched: no buy anywhere before it
    svc.record(user_id=USER_A, data=manual(B, 10, 2))
    svc.record(user_id=USER_A, data=manual(S, 4, 3))  # fine: 10 held at that point
    assert svc.holdings(user_id=USER_A)[0].quantity == D(6)


def test_a_manual_sell_that_creates_new_unmatched_quantity_is_still_rejected(session, svc):
    stored_sell(session, 5, 1)
    svc.record(user_id=USER_A, data=manual(B, 10, 2))
    with pytest.raises(OversellError):
        svc.record(user_id=USER_A, data=manual(S, 11, 3))


def test_holdings_read_survives_an_unmatched_import(session, svc):
    stored_sell(session, 5, 1)
    assert svc.holdings(user_id=USER_A) == []
