"""Statutory charges on equity DELIVERY trades (Feature 017). Pure, stdlib + domain only: no clock, no I/O.

Rates are data supplied by the caller (`config/statutory_charges.toml`), never constants here. Amounts are exact Decimals under
MONEY_CONTEXT and are NOT rounded per order, so they are estimates, not contract-note figures. A trade dated before the first
period has no rates: `pick_period` returns None and the caller reports the charges as unavailable.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.domain.enums import Exchange, TradeSide
from app.domain.numeric import MONEY_CONTEXT

_HUNDRED = Decimal(100)
_ZERO = Decimal(0)


@dataclass(frozen=True)
class ChargeRates:
    """One period of rates. Every `*_pct` is a percentage of turnover (0.1 means 0.1%); GST applies to brokerage + exchange
    transaction charge + SEBI fee. `dp_sell_per_isin_day` is a flat amount (taxes included) charged once per ISIN per sell day."""

    effective_from: date
    stt_buy_pct: Decimal
    stt_sell_pct: Decimal
    stamp_buy_pct: Decimal
    sebi_pct: Decimal
    gst_pct: Decimal
    brokerage_pct: Decimal
    exchange_txn_pct: tuple[tuple[Exchange, Decimal], ...]
    dp_sell_per_isin_day: Decimal

    def __post_init__(self) -> None:
        values = [self.stt_buy_pct, self.stt_sell_pct, self.stamp_buy_pct, self.sebi_pct, self.gst_pct, self.brokerage_pct,
                  self.dp_sell_per_isin_day, *(v for _, v in self.exchange_txn_pct)]
        if any(not isinstance(v, Decimal) or not v.is_finite() or v < 0 for v in values):
            raise ValueError("every rate must be a finite non-negative Decimal")
        if len({e for e, _ in self.exchange_txn_pct}) != len(self.exchange_txn_pct):
            raise ValueError("an exchange appears twice in exchange_txn_pct")

    def exchange_rate(self, exchange: Exchange) -> Decimal | None:
        return dict(self.exchange_txn_pct).get(exchange)


@dataclass(frozen=True)
class ChargeBreakdown:
    stt: Decimal
    stamp_duty: Decimal
    exchange_txn: Decimal
    sebi: Decimal
    brokerage: Decimal
    gst: Decimal
    dp: Decimal

    @property
    def taxes_and_levies(self) -> Decimal:
        """Everything except brokerage (the ledger stores brokerage in `brokerage_fee` and the rest in `taxes`)."""
        return MONEY_CONTEXT.add(MONEY_CONTEXT.add(MONEY_CONTEXT.add(self.stt, self.stamp_duty), MONEY_CONTEXT.add(self.exchange_txn, self.sebi)),
                                 MONEY_CONTEXT.add(self.gst, self.dp))

    @property
    def total(self) -> Decimal:
        return MONEY_CONTEXT.add(self.taxes_and_levies, self.brokerage)


def pick_period(periods: tuple[ChargeRates, ...], on: date) -> ChargeRates | None:
    """The period with the latest `effective_from` <= `on`; None when `on` precedes every period."""
    best = None
    for p in periods:
        if p.effective_from <= on and (best is None or p.effective_from > best.effective_from):
            best = p
    return best


def _pct(amount: Decimal, pct: Decimal) -> Decimal:
    return MONEY_CONTEXT.divide(MONEY_CONTEXT.multiply(amount, pct), _HUNDRED)


def compute_charges(side: TradeSide, exchange: Exchange, quantity: Decimal, price: Decimal, rates: ChargeRates, *,
                    dp_applies: bool = False) -> ChargeBreakdown | None:
    """Charges for one delivery trade; None when the period has no exchange transaction rate for `exchange` (never guessed).

    `dp_applies` is True for the first sell of an ISIN on a day (the caller tracks that)."""
    exch = rates.exchange_rate(exchange)
    if exch is None:
        return None
    turnover = MONEY_CONTEXT.multiply(quantity, price)
    buy = side is TradeSide.BUY
    brokerage = _pct(turnover, rates.brokerage_pct)
    exchange_txn = _pct(turnover, exch)
    sebi = _pct(turnover, rates.sebi_pct)
    gst = _pct(MONEY_CONTEXT.add(MONEY_CONTEXT.add(brokerage, exchange_txn), sebi), rates.gst_pct)
    return ChargeBreakdown(
        stt=_pct(turnover, rates.stt_buy_pct if buy else rates.stt_sell_pct),
        stamp_duty=_pct(turnover, rates.stamp_buy_pct) if buy else _ZERO,
        exchange_txn=exchange_txn, sebi=sebi, brokerage=brokerage, gst=gst,
        dp=rates.dp_sell_per_isin_day if (dp_applies and not buy) else _ZERO,
    )
