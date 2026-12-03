"""Feature 017: gross versus net-of-charges holdings cost and realized P&L, from the effective ledger.

Gross uses the fees stored on each trade (imports store 0 with `charges_provided=false`). Net adds ESTIMATED statutory charges
to those unknown-charge trades only (`domain/statutory_charges.py`, rates from config); fees the user typed are used as entered.
Both go through the same tolerant fold, so an unmatched sell has no realized P&L in either. A trade with no rates for its
date or exchange is counted and left uncharged, never guessed. Pure apart from the inputs; no clock, no I/O.
"""

from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal

from app.domain.corporate_action import CorporateAction
from app.domain.holding_key import HoldingKey
from app.domain.numeric import MONEY_CONTEXT
from app.domain.statutory_charges import ChargeBreakdown, compute_charges, pick_period
from app.domain.timezones import IST
from app.services.charges_config import ChargesConfig
from app.services.holdings import LedgerEntry, canonical_order, fold_ledger, holding_key

_ZERO = Decimal(0)
KINDS = ("stt", "stamp_duty", "exchange_txn", "sebi", "brokerage", "gst", "dp")


@dataclass(frozen=True)
class HoldingCharges:
    key: HoldingKey
    name: str | None
    quantity: Decimal
    invested_gross: Decimal
    invested_net: Decimal


@dataclass(frozen=True)
class RealizedCharges:
    key: HoldingKey
    realized_gross: Decimal | None  # None when a sold share has no buy yet
    realized_net: Decimal | None
    unmatched_quantity: Decimal


@dataclass(frozen=True)
class ChargesReport:
    status: str  # ESTIMATED, PARTIAL (some trades had no rates), UNAVAILABLE (no rates) or NOT_NEEDED (all charges were provided)
    config: ChargesConfig | None
    totals: dict[str, Decimal] | None  # by kind plus "total"; None when UNAVAILABLE
    trades_estimated: int
    trades_provided: int  # charges came with the trade: used as entered
    trades_without_rates: int
    holdings: tuple[HoldingCharges, ...]
    realized: tuple[RealizedCharges, ...]


def realized_totals(report: ChargesReport) -> tuple[Decimal | None, Decimal | None, str | None, str | None]:
    """(gross, net, why gross is missing, why net is missing). One place, so Overview and the audit card cannot disagree.
    Gross is None when any sold share has no earlier buy; net is also None when charges could not be estimated."""
    rows = list(report.realized)
    if any(r.realized_gross is None for r in rows):
        why = "Some sold shares have no earlier buy in your tradebooks yet."
        return None, None, why, why
    gross = _ZERO
    for r in rows:
        gross = MONEY_CONTEXT.add(gross, r.realized_gross)
    if report.status == "UNAVAILABLE" or any(r.realized_net is None for r in rows):
        return gross, None, None, "No statutory rates are available, so net-of-charges is not shown."
    net = _ZERO
    for r in rows:
        net = MONEY_CONTEXT.add(net, r.realized_net)
    return gross, net, None, None


def per_trade_charges(entries: list[LedgerEntry], config: ChargesConfig | None) -> tuple[dict, int, int]:
    """(estimated charges by entry id, trades whose charges were provided, trades with no rates). Only trades that came without
    charges are estimated; a DP charge falls on the first sell of an ISIN per IST day. One place, shared by the net-of-charges
    view and the breakdown tool."""
    out: dict = {}
    provided = without = 0
    dp_seen: set = set()
    for e in canonical_order(entries):
        if e.charges_provided:
            provided += 1
            continue
        day = e.trade_timestamp.astimezone(IST).date()
        period = None if config is None else pick_period(config.periods, day)
        charge = None
        if period is not None:
            day_key = (holding_key(e), day)
            charge = compute_charges(e.side, e.instrument.exchange, e.quantity, e.price_per_unit, period, dp_applies=day_key not in dp_seen)
            if charge is not None and e.side.value == "SELL":
                dp_seen.add(day_key)
        if charge is None:
            without += 1
        else:
            out[e.id] = charge
    return out, provided, without


def estimate_charges(entries: list[LedgerEntry], config: ChargesConfig | None, *, as_of: datetime | None = None,
                     corporate_actions: tuple[CorporateAction, ...] = ()) -> ChargesReport:
    if as_of is not None:
        if as_of.tzinfo is None or as_of.utcoffset() is None:
            raise ValueError("as_of must be timezone-aware")
        entries = [e for e in entries if e.trade_timestamp <= as_of]
    gross = fold_ledger(entries, as_of, corporate_actions, strict=False)

    per_trade, provided, without = per_trade_charges(entries, config)
    sums = {k: _ZERO for k in KINDS}
    for charge in per_trade.values():
        for k in KINDS:
            sums[k] = MONEY_CONTEXT.add(sums[k], getattr(charge, k))
    estimated = len(per_trade)
    net_entries = [e if e.id not in per_trade else replace(
        e, brokerage_fee=MONEY_CONTEXT.add(e.brokerage_fee, per_trade[e.id].brokerage),
        taxes=MONEY_CONTEXT.add(e.taxes, per_trade[e.id].taxes_and_levies)) for e in canonical_order(entries)]
    net = fold_ledger(net_entries, as_of, corporate_actions, strict=False)

    net_hold = {h.key: h for h in net.holdings}
    holdings = tuple(HoldingCharges(h.key, h.name, h.quantity, h.invested_amount, net_hold[h.key].invested_amount)
                     for h in gross.holdings)
    net_real = {r.key: r for r in net.realized}
    realized = tuple(RealizedCharges(r.key, r.realized_pnl, net_real[r.key].realized_pnl, r.unmatched_quantity)
                     for r in gross.realized)
    totals = None
    if estimated:
        totals = {**sums, "total": sum(sums.values(), _ZERO)}
    if estimated == 0 and without == 0:
        status = "NOT_NEEDED"  # every trade came with its own charges: net equals gross, with or without a rates file
    elif estimated == 0:
        status = "UNAVAILABLE"  # no rates at all, or none for any trade that needed them
    elif without > 0:
        status = "PARTIAL"  # some trades were charged, some had no rates for their date or exchange
    else:
        status = "ESTIMATED"
    return ChargesReport(status, config, totals, estimated, provided, without, holdings, realized)
