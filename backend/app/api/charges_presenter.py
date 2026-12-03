"""Feature 017: builds the charges response from the service report. All wording for people lives here and in domain/display."""

from decimal import Decimal

from app.domain.display import format_date
from app.schemas.charges import ChargesOut, ChargeTotalsOut, HoldingChargesOut, RealizedChargesOut
from app.services.charges import ChargesReport
from app.services.charges_config import ChargesConfig
from app.domain.numeric import MONEY_CONTEXT

_STATUS_TEXT = {
    "ESTIMATED": "Net figures add estimated statutory charges to trades that came without fees.",
    "PARTIAL": "Some trades had no rates for their date or exchange and were left uncharged, so net figures are incomplete.",
    "UNAVAILABLE": "No statutory rates are available for these trades, so net-of-charges figures are not shown.",
    "NOT_NEEDED": "Every trade carries its own charges, so net equals gross.",
}


def _assumptions(config: ChargesConfig | None) -> list[str]:
    out = ["Equity delivery trades only; intraday and derivatives are not modelled.",
           "Charges are estimated only for imported trades whose file had no fees; fees you typed in are used as entered.",
           "Amounts are not rounded per order the way a contract note is, so figures differ slightly from your broker's."]
    if config is not None:
        out.append("A DP charge per ISIN per sell day is included at the configured amount." if config.dp_included
                   else "DP charges are not included (no amount is configured).")
        out.append("Brokerage is as configured" + (" (zero for delivery at some brokers)." if all(p.brokerage_pct == 0 for p in config.periods) else "."))
    return out


def present_charges(report: ChargesReport) -> ChargesOut:
    cfg = report.config
    verified = None if cfg is None else cfg.verified_on
    if cfg is None:
        confidence, confidence_text = None, "No rates file is configured."
    elif verified is None:
        confidence = "UNVERIFIED_RATES"
        confidence_text = ("The rates are configured but not verified against the exchanges, SEBI or your broker. "
                           "Treat net figures as rough estimates.")
    else:
        confidence = "VERIFIED_RATES"
        confidence_text = f"Rates as configured, verified on {format_date(verified)}. Still an estimate: contract notes round each order."
    t = report.totals
    totals = None if t is None else ChargeTotalsOut(**t)
    holdings = []
    for h in report.holdings:
        net = h.invested_net if report.status != "UNAVAILABLE" else None
        charges = None if net is None else MONEY_CONTEXT.subtract(net, h.invested_gross)
        holdings.append(HoldingChargesOut(isin=h.key.isin, name=h.name, quantity=h.quantity, invested_gross=h.invested_gross,
                                          invested_net=net, charges=charges))
    realized = []
    for r in report.realized:
        net = r.realized_net if report.status != "UNAVAILABLE" else None
        charges = None if net is None or r.realized_gross is None else MONEY_CONTEXT.subtract(r.realized_gross, net)
        realized.append(RealizedChargesOut(
            isin=r.key.isin, realized_gross=r.realized_gross, realized_net=net, charges=charges, unmatched_quantity=r.unmatched_quantity,
            note="Some sold shares have no earlier buy in your tradebooks yet." if r.unmatched_quantity > Decimal(0) else None))
    return ChargesOut(
        status=report.status, status_text=_STATUS_TEXT[report.status], confidence=confidence, confidence_text=confidence_text,
        rates_verified_on=None if verified is None else format_date(verified), assumptions=_assumptions(cfg),
        trades_estimated=report.trades_estimated, trades_provided=report.trades_provided,
        trades_without_rates=report.trades_without_rates, totals=totals, holdings=holdings, realized=realized)
