"""Feature 018: the calm Overview numbers, composed from parts that already exist. Pure: no clock, no I/O.

Rule: a total whose part is missing is None with a reason, never a silent 0 or a partial sum shown as whole. Typed balances are
the user's own entries (dated, as entered). Trading cashflow comes from the ledger only; transfers between accounts are not
modelled, so it is labelled trading cashflow and never income or expense.
"""

from dataclasses import dataclass, field
from decimal import Decimal

from app.domain.enums import TradeSide
from app.domain.numeric import MONEY_CONTEXT
from app.services.charges import ChargesReport
from app.services.holdings import LedgerEntry
from app.services.portfolio_summary import PortfolioSummary, ValuationStatus
from app.services.sources import SourceState

_ZERO = Decimal(0)


@dataclass(frozen=True)
class OverviewData:
    holdings_value: Decimal | None
    typed_assets: Decimal | None
    total_assets: Decimal | None
    liabilities: Decimal | None
    net_worth: Decimal | None
    realized_gross: Decimal | None
    realized_net: Decimal | None
    unrealized: Decimal | None
    credits: Decimal  # sell trade value
    debits: Decimal  # buy trade value
    net_cashflow: Decimal
    status: str  # COMPLETE, PARTIAL or UNAVAILABLE for the asset side
    reasons: dict[str, str] = field(default_factory=dict)
    holdings_count: int = 0
    valued_count: int = 0
    asset_sources_without_balance: int = 0
    liability_sources_without_balance: int = 0
    stale_sources: int = 0


def _sum(values: list[Decimal]) -> Decimal:
    total = _ZERO
    for v in values:
        total = MONEY_CONTEXT.add(total, v)
    return total


def build_overview(summary: PortfolioSummary, charges: ChargesReport, states: list[SourceState], entries: list[LedgerEntry]) -> OverviewData:
    reasons: dict[str, str] = {}
    asset_states = [s for s in states if not s.is_liability]
    liab_states = [s for s in states if s.is_liability]

    # assets: market value of holdings (existing valuation rules) plus typed asset balances
    holdings_value = summary.total_market_value
    if holdings_value is None:
        reasons["holdings_value"] = "No holding could be priced, so their value is not known."
    typed_assets = _sum([s.latest.amount for s in asset_states if s.latest is not None]) if any(s.latest for s in asset_states) else None
    if typed_assets is None:
        reasons["typed_assets"] = "No bank, demat or cash balance has been entered."
    if holdings_value is None:
        total_assets = None
        reasons["total_assets"] = reasons["holdings_value"]
    else:
        total_assets = MONEY_CONTEXT.add(holdings_value, typed_assets if typed_assets is not None else _ZERO)
    status = summary.valuation_status.value
    if status == ValuationStatus.PARTIAL.value:
        reasons["total_assets_note"] = f"Only {sum(1 for h in summary.holdings if h.quote is not None)} of {len(summary.holdings)} holdings could be priced."

    # liabilities: typed only, never assumed to be zero
    liabilities = _sum([s.latest.amount for s in liab_states if s.latest is not None]) if any(s.latest for s in liab_states) else None
    liab_missing = sum(1 for s in liab_states if s.latest is None)
    if liabilities is None:
        reasons["liabilities"] = (
            f"{liab_missing} loan or credit source has no balance entered, so liabilities are not known." if liab_missing
            else "No loan or credit balance has been entered. Add one under Sources if you have any.")
    if liabilities is not None and liab_missing:
        liabilities = None  # a known part of a known set is not the whole
        reasons["liabilities"] = f"{liab_missing} loan or credit source has no balance entered, so the total is not known."

    if total_assets is None or liabilities is None or status == ValuationStatus.PARTIAL.value:
        net_worth = None
        reasons["net_worth"] = ("Net worth needs every asset priced and every liability entered. "
                                + (reasons.get("liabilities") or reasons.get("total_assets") or "Some holdings could not be priced."))
    else:
        net_worth = MONEY_CONTEXT.subtract(total_assets, liabilities)

    # realized (gross and net of estimated charges) and unrealized
    realized = list(charges.realized)
    if any(r.realized_gross is None for r in realized):
        realized_gross = realized_net = None
        reasons["realized_gross"] = reasons["realized_net"] = "Some sold shares have no earlier buy in your tradebooks yet."
    else:
        realized_gross = _sum([r.realized_gross for r in realized])
        if charges.status in ("UNAVAILABLE",) or any(r.realized_net is None for r in realized):
            realized_net = None
            reasons["realized_net"] = "No statutory rates are available, so net-of-charges is not shown."
        else:
            realized_net = _sum([r.realized_net for r in realized])
    unrealized = summary.total_unrealized_pnl
    if unrealized is None:
        reasons["unrealized"] = ("Some buy-side charges are unknown, so profit and loss is not stated." if not summary.cost_basis_complete
                                 else "Prices are not available for every holding.")

    credits = _sum([MONEY_CONTEXT.multiply(e.quantity, e.price_per_unit) for e in entries if e.side is TradeSide.SELL])
    debits = _sum([MONEY_CONTEXT.multiply(e.quantity, e.price_per_unit) for e in entries if e.side is TradeSide.BUY])
    return OverviewData(
        holdings_value, typed_assets, total_assets, liabilities, net_worth, realized_gross, realized_net, unrealized, credits, debits,
        MONEY_CONTEXT.subtract(credits, debits), status, reasons, len(summary.holdings),
        sum(1 for h in summary.holdings if h.quote is not None), sum(1 for s in asset_states if s.latest is None),
        liab_missing, sum(1 for s in states if s.status == "STALE"))
