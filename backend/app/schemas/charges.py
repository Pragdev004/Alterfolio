"""Feature 017: response for GET /portfolio/charges. Every figure has a server-built `x_display`; the frontend formats nothing."""

from typing import Literal

from app.schemas.display import WithDisplay
from app.schemas.trade import MoneyOut, QtyOut

_NO_RATES = "No statutory rates are available for these trades, so charges are not estimated."


class ChargeTotalsOut(WithDisplay):
    stt: MoneyOut
    stamp_duty: MoneyOut
    exchange_txn: MoneyOut
    sebi: MoneyOut
    brokerage: MoneyOut
    gst: MoneyOut
    dp: MoneyOut
    total: MoneyOut


class HoldingChargesOut(WithDisplay):
    isin: str | None
    name: str | None
    quantity: QtyOut
    invested_gross: MoneyOut  # stored fees only (imports store none)
    invested_net: MoneyOut | None  # gross plus estimated buy-side charges; None when charges could not be estimated
    charges: MoneyOut | None

    def unavailable_reasons(self) -> dict[str, str]:
        return {"invested_net": _NO_RATES, "charges": _NO_RATES}


class RealizedChargesOut(WithDisplay):
    isin: str | None
    realized_gross: MoneyOut | None
    realized_net: MoneyOut | None
    charges: MoneyOut | None  # gross minus net
    unmatched_quantity: QtyOut
    note: str | None = None

    def unavailable_reasons(self) -> dict[str, str]:
        if self.unmatched_quantity > 0:
            why = "Some sold shares have no earlier buy in your tradebooks yet, so their cost is unknown."
            return {"realized_gross": why, "realized_net": why, "charges": why}
        return {"realized_net": _NO_RATES, "charges": _NO_RATES}


class ChargesOut(WithDisplay):
    status: Literal["ESTIMATED", "PARTIAL", "UNAVAILABLE", "NOT_NEEDED"]
    status_text: str
    confidence: Literal["UNVERIFIED_RATES", "VERIFIED_RATES"] | None
    confidence_text: str
    rates_verified_on: str | None  # server-formatted date, None while unverified
    assumptions: list[str]
    trades_estimated: int
    trades_provided: int
    trades_without_rates: int
    totals: ChargeTotalsOut | None
    holdings: list[HoldingChargesOut]
    realized: list[RealizedChargesOut]
