"""Feature 014 step 4: splits and bonuses in the pure holdings fold."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal as D
from uuid import uuid4

import pytest

from app.domain.corporate_action import ActionKind, CorporateAction
from app.domain.enums import AssetType, Exchange, MarketSession, TradeSide
from app.domain.holding_key import HoldingKey
from app.domain.instrument import Instrument
from app.domain.timezones import IST
from app.repositories.trade_repository import TradeRepository
from app.services.errors import CorporateActionError, OversellError
from app.services.holdings import LedgerEntry, find_oversell, fold_holdings, fold_ledger
from app.services.ledger import LedgerService, TradeInput
from tests.conftest import USER_A, USER_B

ISIN = "INE000A01010"
OTHER = "INE000B01010"
UTC = timezone.utc
T0 = datetime(2024, 1, 10, 5, 0, tzinfo=UTC)


def entry(side, qty, price, when, *, isin=ISIN, exchange=Exchange.NSE, symbol="AAA"):
    return LedgerEntry(
        id=uuid4(), instrument=Instrument(symbol, exchange), side=side, quantity=D(qty), price_per_unit=D(price),
        brokerage_fee=D(0), taxes=D(0), trade_timestamp=when, recorded_at=when, isin=isin)


def bonus(ex=date(2024, 6, 3), mult="2", isin=ISIN):
    return CorporateAction(isin, ex, ActionKind.BONUS, D(mult))


def test_action_validation():
    with pytest.raises(ValueError):
        CorporateAction(ISIN, date(2024, 1, 1), ActionKind.SPLIT, D(1))
    with pytest.raises(ValueError):
        CorporateAction(ISIN, date(2024, 1, 1), ActionKind.SPLIT, 2)  # not a Decimal
    with pytest.raises(ValueError):
        CorporateAction(" ", date(2024, 1, 1), ActionKind.SPLIT, D(2))
    with pytest.raises(ValueError):
        CorporateAction(ISIN, date(2024, 1, 1), ActionKind.SPLIT, D("NaN"))


def test_without_the_action_a_post_bonus_sell_is_an_oversell():
    entries = [entry(TradeSide.BUY, 100, 200, T0), entry(TradeSide.SELL, 150, 120, datetime(2024, 7, 1, 5, tzinfo=UTC))]
    with pytest.raises(OversellError):
        fold_holdings(entries)


def test_bonus_then_sell_is_valid_and_cost_is_unchanged():
    entries = [entry(TradeSide.BUY, 100, 200, T0), entry(TradeSide.SELL, 150, 120, datetime(2024, 7, 1, 5, tzinfo=UTC))]
    summary = fold_ledger(entries, corporate_actions=(bonus(),))
    (h,) = summary.holdings
    assert h.quantity == D(50)
    assert h.invested_amount == D(20000) - D(15000)  # 150 of 200 shares sold at the derived 100 average
    assert summary.realized[0].cost_of_sold == D(15000)
    assert summary.realized[0].realized_pnl == D(18000) - D(15000)


def test_average_cost_is_derived_not_stored():
    (h,) = fold_holdings([entry(TradeSide.BUY, 100, 200, T0)], corporate_actions=(bonus(),))
    assert (h.quantity, h.invested_amount, h.average_buy_price) == (D(200), D(20000), D(100))


def test_split_uses_the_same_mechanism():
    split = CorporateAction(ISIN, date(2024, 6, 3), ActionKind.SPLIT, D(5))
    (h,) = fold_holdings([entry(TradeSide.BUY, 10, 1000, T0)], corporate_actions=(split,))
    assert (h.quantity, h.average_buy_price) == (D(50), D(200))


def test_ex_date_boundary_in_ist():
    # ex-date 3 Jun 2024 starts at 00:00 IST = 2 Jun 18:30 UTC. A buy at 2 Jun 18:29 UTC is pre-action, 18:30 is post-action.
    start = datetime(2024, 6, 3, tzinfo=IST).astimezone(UTC)
    before = entry(TradeSide.BUY, 10, 100, start - timedelta(minutes=1))
    after = entry(TradeSide.BUY, 10, 100, start)
    (h,) = fold_holdings([before, after], corporate_actions=(bonus(),))
    assert h.quantity == D(30)  # 10 doubled to 20, plus 10 bought on the ex-date


def test_point_in_time_future_action_changes_nothing():
    entries = [entry(TradeSide.BUY, 100, 200, T0)]
    as_of = datetime(2024, 6, 2, tzinfo=UTC)
    with_future = fold_holdings(entries, as_of=as_of, corporate_actions=(bonus(),))
    without = fold_holdings(entries, as_of=as_of)
    assert with_future == without
    assert fold_holdings(entries, as_of=datetime(2024, 6, 4, tzinfo=UTC), corporate_actions=(bonus(),))[0].quantity == D(200)


def test_action_after_the_last_trade_still_applies():
    (h,) = fold_holdings([entry(TradeSide.BUY, 7, 10, T0)], corporate_actions=(bonus(ex=date(2030, 1, 1)),))
    assert h.quantity == D(14)


def test_other_isin_and_closed_position_are_untouched():
    entries = [entry(TradeSide.BUY, 10, 10, T0, isin=OTHER, symbol="BBB"),
               entry(TradeSide.BUY, 5, 10, T0), entry(TradeSide.SELL, 5, 11, T0 + timedelta(days=1))]
    holdings = fold_holdings(entries, corporate_actions=(bonus(),))
    assert [(h.key.isin, h.quantity) for h in holdings] == [(OTHER, D(10))]


def test_nse_and_bse_listings_of_one_isin_are_adjusted_once():
    entries = [entry(TradeSide.BUY, 10, 100, T0), entry(TradeSide.BUY, 10, 100, T0 + timedelta(hours=1), exchange=Exchange.BSE)]
    (h,) = fold_holdings(entries, corporate_actions=(bonus(),))
    assert h.quantity == D(40)


def test_fractional_result_is_rejected_never_rounded():
    three_for_two = CorporateAction(ISIN, date(2024, 6, 3), ActionKind.BONUS, D("2.5"))
    with pytest.raises(CorporateActionError, match="whole number"):
        fold_holdings([entry(TradeSide.BUY, 3, 10, T0)], corporate_actions=(three_for_two,))
    (h,) = fold_holdings([entry(TradeSide.BUY, 4, 10, T0)], corporate_actions=(three_for_two,))
    assert h.quantity == D(10)


def test_find_oversell_honours_actions_with_a_custom_group_key():
    buy, sell = entry(TradeSide.BUY, 100, 200, T0), entry(TradeSide.SELL, 150, 120, datetime(2024, 7, 1, 5, tzinfo=UTC))
    key = HoldingKey.for_isin(ISIN)
    keys = {buy.id: key, sell.id: key}
    assert find_oversell([buy, sell], group_key=lambda e: keys[e.id]) is not None
    assert find_oversell([buy, sell], group_key=lambda e: keys[e.id], corporate_actions=(bonus(),)) is None


def test_two_actions_apply_in_date_order():
    actions = (bonus(ex=date(2024, 9, 2)), CorporateAction(ISIN, date(2024, 6, 3), ActionKind.SPLIT, D(5)))
    (h,) = fold_holdings([entry(TradeSide.BUY, 10, 100, T0)], corporate_actions=actions)
    assert h.quantity == D(100)


# ---- loader and service wiring ------------------------------------------------------------------------------------------

def test_loader_reads_actions_and_is_strict(tmp_path):
    from app.services.analysis_toml import load_ledger_actions
    assert load_ledger_actions(tmp_path / "missing.toml") == ()
    p = tmp_path / "a.toml"
    p.write_text('[[action]]\nisin = "INE000A01010"\nex_date = "2024-10-28"\nkind = "bonus"\nmultiplier = "2"\n', encoding="utf-8")
    (a,) = load_ledger_actions(p)
    assert (a.isin, a.ex_date, a.kind, a.quantity_multiplier) == ("INE000A01010", date(2024, 10, 28), ActionKind.BONUS, D(2))
    for bad in ('multiplier = 2', 'multiplier = "1"', 'multiplier = "x"'):
        p.write_text(f'[[action]]\nisin = "INE000A01010"\nex_date = "2024-10-28"\nkind = "bonus"\n{bad}\n', encoding="utf-8")
        with pytest.raises(ValueError):
            load_ledger_actions(p)
    p.write_text('[[action]]\nisin = "INE000A01010"\nex_date = "2024-10-28"\nkind = "demerger"\nmultiplier = "2"\n', encoding="utf-8")
    with pytest.raises(ValueError):
        load_ledger_actions(p)
    p.write_text('[[action]]\nisin = "INE000A01010"\nex_date = "2024-10-28"\nkind = "bonus"\nmultiplier = "2"\nextra = 1\n', encoding="utf-8")
    with pytest.raises(ValueError, match="keys must be exactly"):
        load_ledger_actions(p)


def test_the_shipped_register_file_parses_and_is_empty():
    from pathlib import Path
    from app.services.analysis_toml import load_ledger_actions
    assert load_ledger_actions(Path(__file__).resolve().parents[1] / "config" / "ledger_corporate_actions.toml") == ()


def test_ledger_service_accepts_a_post_bonus_sell_only_with_the_action(session, clock, id_factory):
    isin = "ZZ0RELIANCE0"[:12]
    def ti(side, qty, when):
        return TradeInput(symbol="RELIANCE", name="Reliance", asset_type=AssetType.STOCK, exchange=Exchange.NSE, side=side,
                          quantity=D(qty), price_per_unit=D(100), trade_timestamp=when, market_session=MarketSession.REGULAR, isin=isin)
    action = CorporateAction(isin, (T0 + timedelta(days=5)).date(), ActionKind.BONUS, D(2))
    plain = LedgerService(TradeRepository(session), clock=clock, id_factory=id_factory)
    adjusted = LedgerService(TradeRepository(session), clock=clock, id_factory=id_factory, corporate_actions=(action,))
    adjusted.record(user_id=USER_A, data=ti(TradeSide.BUY, 10, T0))
    sell = ti(TradeSide.SELL, 15, T0 + timedelta(days=10))
    with pytest.raises(OversellError):
        plain.record(user_id=USER_A, data=sell)
    adjusted.record(user_id=USER_A, data=sell)
    (h,) = adjusted.holdings(user_id=USER_A)
    assert h.quantity == D(5)
    assert adjusted.holdings(user_id=USER_B) == []  # user-scoped
