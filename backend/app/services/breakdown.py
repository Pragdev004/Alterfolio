"""Feature 019: manual_breakdown. Exact Decimal tables for a holding, a date range, one import batch or a cashflow slice.

Typed parameters in, numbers out: no model is involved, nothing is estimated beyond the same statutory-charge estimate the rest of
the app uses (labelled as an estimate per row). User-scoped (the entries passed in are the user's own) and point-in-time (`as_of`
cuts by trade time). A slice that is too large is refused, never truncated. Pure apart from its inputs.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal
from typing import Literal
from uuid import UUID

from app.domain.corporate_action import CorporateAction
from app.domain.enums import TradeSide
from app.domain.numeric import MONEY_CONTEXT
from app.domain.timezones import IST
from app.services.charges import per_trade_charges
from app.services.charges_config import ChargesConfig
from app.services.errors import InvalidBreakdownInputError
from app.services.holdings import LedgerEntry, canonical_order, fold_ledger, holding_key

MAX_ROWS = 500
MAX_SPAN_DAYS = 3660
Kind = Literal["holding", "date_range", "batch", "cashflow"]
_ZERO = Decimal(0)


@dataclass(frozen=True)
class Cell:
    """`value` is exact (Decimal, date or text; None = unavailable); `kind` tells the presenter how to show it."""

    value: Decimal | date | str | None
    kind: str  # date | text | qty | price | inr | count


@dataclass(frozen=True)
class Breakdown:
    kind: str
    title: str
    columns: tuple[str, ...]
    rows: tuple[tuple[Cell, ...], ...]
    totals: tuple[tuple[str, Cell], ...]
    notes: tuple[str, ...] = field(default_factory=tuple)


def _day(e: LedgerEntry) -> date:
    return e.trade_timestamp.astimezone(IST).date()


def _value(e: LedgerEntry) -> Decimal:
    return MONEY_CONTEXT.multiply(e.quantity, e.price_per_unit)


def _sum(values) -> Decimal:
    total = _ZERO
    for v in values:
        total = MONEY_CONTEXT.add(total, v)
    return total


def _check_range(start: date | None, end: date | None) -> tuple[date, date]:
    if start is None or end is None:
        raise InvalidBreakdownInputError("from_date and to_date are required")
    if end < start:
        raise InvalidBreakdownInputError("to_date is before from_date")
    if (end - start).days > MAX_SPAN_DAYS:
        raise InvalidBreakdownInputError(f"the range is longer than {MAX_SPAN_DAYS} days")
    return start, end


def _cap(rows: list) -> None:
    if len(rows) > MAX_ROWS:
        raise InvalidBreakdownInputError(f"{len(rows)} rows is more than the {MAX_ROWS} allowed; narrow the range")


def build_breakdown(entries: list[LedgerEntry], kind: Kind, *, config: ChargesConfig | None,
                    corporate_actions: tuple[CorporateAction, ...] = (), isin: str | None = None, start: date | None = None,
                    end: date | None = None, batch_id: UUID | None = None, as_of: date | None = None,
                    batch_note: str | None = None) -> Breakdown:
    if as_of is not None:
        cutoff = datetime.combine(as_of, time.max, tzinfo=IST)
        entries = [e for e in entries if e.trade_timestamp <= cutoff]
    charges, _, _ = per_trade_charges(entries, config)

    def charge_cell(e: LedgerEntry) -> tuple[Cell, Cell]:
        if e.charges_provided:
            return Cell(MONEY_CONTEXT.add(e.brokerage_fee, e.taxes), "inr"), Cell("as entered", "text")
        c = charges.get(e.id)
        return (Cell(c.total, "inr"), Cell("estimated", "text")) if c is not None else (Cell(None, "inr"), Cell("no rates", "text"))

    est_total = Cell(_sum(c.total for c in charges.values()) if charges else None, "inr")
    notes = ["Charges marked estimated use the configured statutory rates and are not contract note figures."]

    if kind == "holding":
        if not isin:
            raise InvalidBreakdownInputError("isin is required for a holding breakdown")
        rows_in = [e for e in canonical_order(entries) if holding_key(e).isin == isin]
        _cap(rows_in)
        rows = []
        for i, e in enumerate(rows_in):
            state = fold_ledger(rows_in[: i + 1], None, corporate_actions, strict=False)
            held = next((h for h in state.holdings if h.key.isin == isin), None)
            realized = next((r for r in state.realized if r.key.isin == isin), None)
            unmatched = realized.unmatched_quantity if realized is not None else _ZERO
            charge, basis = charge_cell(e)
            rows.append((Cell(_day(e), "date"), Cell(e.side.value, "text"), Cell(e.instrument.exchange.value, "text"), Cell(e.quantity, "qty"),
                         Cell(e.price_per_unit, "price"), Cell(_value(e), "inr"), charge, basis,
                         Cell(held.quantity if held else _ZERO, "qty"), Cell(held.average_buy_price if held else None, "price"),
                         Cell(f"{unmatched.normalize():f} sold shares have no earlier buy yet" if unmatched > 0 else "", "text")))
        buys = _sum(_value(e) for e in rows_in if e.side is TradeSide.BUY)
        sells = _sum(_value(e) for e in rows_in if e.side is TradeSide.SELL)
        final = fold_ledger(rows_in, None, corporate_actions, strict=False) if rows_in else None
        held = next((h for h in final.holdings if h.key.isin == isin), None) if final else None
        return Breakdown(kind, "Holding breakdown",
                         ("Date", "Side", "Exchange", "Quantity", "Price", "Value", "Charges", "Charge basis", "Held after", "Average cost after", "Note"),
                         tuple(rows), (("Bought", Cell(buys, "inr")), ("Sold", Cell(sells, "inr")), ("Charges, estimated", est_total),
                                       ("Quantity held", Cell(held.quantity if held else _ZERO, "qty")),
                                       ("Invested in what is held", Cell(held.invested_amount if held else _ZERO, "inr"))), tuple(notes))

    if kind in ("date_range", "cashflow"):
        a, b = _check_range(start, end)
        scoped = [e for e in canonical_order(entries) if a <= _day(e) <= b]
    elif kind == "batch":
        if batch_id is None:
            raise InvalidBreakdownInputError("batch_id is required for a batch breakdown")
        scoped = [e for e in canonical_order(entries) if e.import_batch_id == batch_id]
        if batch_note:
            notes.append(batch_note)
    else:
        raise InvalidBreakdownInputError("kind must be holding, date_range, batch or cashflow")

    if kind == "cashflow":
        by_month: dict[tuple[int, int], list[Decimal]] = defaultdict(lambda: [_ZERO, _ZERO])
        for e in scoped:
            d = _day(e)
            slot = by_month[(d.year, d.month)]
            slot[0 if e.side is TradeSide.SELL else 1] = MONEY_CONTEXT.add(slot[0 if e.side is TradeSide.SELL else 1], _value(e))
        rows = [(Cell(date(y, m, 1), "month"), Cell(c, "inr"), Cell(d, "inr"), Cell(MONEY_CONTEXT.subtract(c, d), "inr"))
                for (y, m), (c, d) in sorted(by_month.items())]
        credits = _sum(r[1].value for r in rows)
        debits = _sum(r[2].value for r in rows)
        return Breakdown(kind, "Trading cashflow", ("Month", "Credits (sells)", "Debits (buys)", "Net"), tuple(rows),
                         (("Credits", Cell(credits, "inr")), ("Debits", Cell(debits, "inr")), ("Net", Cell(MONEY_CONTEXT.subtract(credits, debits), "inr"))),
                         ("Trading cashflow only: sell value in, buy value out, before charges. Transfers between accounts are not modelled.",))

    _cap(scoped)
    rows = []
    for e in scoped:
        charge, basis = charge_cell(e)
        rows.append((Cell(_day(e), "date"), Cell(e.instrument.symbol, "text"), Cell(e.side.value, "text"), Cell(e.quantity, "qty"),
                     Cell(e.price_per_unit, "price"), Cell(_value(e), "inr"), charge, basis))
    buys = _sum(_value(e) for e in scoped if e.side is TradeSide.BUY)
    sells = _sum(_value(e) for e in scoped if e.side is TradeSide.SELL)
    title = "Import batch breakdown" if kind == "batch" else "Date range breakdown"
    return Breakdown(kind, title, ("Date", "Symbol", "Side", "Quantity", "Price", "Value", "Charges", "Charge basis"), tuple(rows),
                     (("Trades", Cell(Decimal(len(scoped)), "count")), ("Bought", Cell(buys, "inr")), ("Sold", Cell(sells, "inr")),
                      ("Sold less bought", Cell(MONEY_CONTEXT.subtract(sells, buys), "inr")), ("Charges, estimated", est_total)), tuple(notes))
