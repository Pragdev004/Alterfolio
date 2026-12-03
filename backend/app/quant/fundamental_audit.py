"""Feature 021: deterministic Graham-Buffett business and cash-quality checklist. Pure: stdlib and `app.domain` only, no clock, no I/O.

Every check returns PASS, FLAG or UNAVAILABLE with exact `Decimal` metrics and a reason. A check is a REVIEW TRIGGER about past reported
statements, never a verdict, a valuation or a forecast. A missing statement line makes its checks UNAVAILABLE: nothing is estimated.
Point-in-time: the module drops any statement whose `filing_date` is after `as_of` and any trade after `as_of`, whatever the caller passed.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from app.domain.numeric import MONEY_CONTEXT

SCHEMA_VERSION = 1
PASS, FLAG, UNAVAILABLE = "PASS", "FLAG", "UNAVAILABLE"
GRAHAM, BUFFETT, GOVERNANCE, POSITION = "GRAHAM", "BUFFETT", "GOVERNANCE", "POSITION"
ANNUAL = "ANNUAL"
_ZERO, _ONE = Decimal(0), Decimal(1)
NOT_MEANINGFUL_FINANCIAL = "not meaningful for banks and other financial companies, whose balance sheets work differently"
NOT_MEANINGFUL_FINANCIAL_CASH = ("not meaningful for banks and other financial companies: their operating cash flow mostly reflects deposits and "
                                 "loans, not cash earned by the business")


@dataclass(frozen=True)
class Thresholds:
    """Review triggers. Conventions, not laws: stated as such wherever a result is shown. All overridable."""

    min_years: int = 3
    max_debt_to_equity: Decimal = Decimal("1")
    min_current_ratio: Decimal = Decimal("1.5")
    min_interest_coverage: Decimal = Decimal("3")
    min_cash_conversion: Decimal = Decimal("0.8")
    min_roe: Decimal = Decimal("0.12")
    min_roce: Decimal = Decimal("0.12")
    max_leverage_for_returns: Decimal = Decimal("2")
    stale_after_days: int = 548  # about 18 months since the latest annual period end
    max_receivables_gap: Decimal = Decimal("0.15")  # receivables growth above revenue growth by more than this


@dataclass(frozen=True)
class Statement:
    period_end: date
    period_kind: str  # "ANNUAL" or "QUARTERLY"
    filing_date: date
    filing_date_basis: str  # "EXCHANGE" or "ASSUMED_LAG"
    doc_id: str
    lines: Mapping[str, Decimal]  # whole-rupee statement lines; a missing line is absent, never zero


@dataclass(frozen=True)
class TradeEvent:
    when: date
    side: str  # "BUY" or "SELL"
    quantity: Decimal
    price: Decimal


@dataclass(frozen=True)
class AuditInputs:
    symbol: str
    isin: str
    as_of: date
    statements: Sequence[Statement]
    is_financial: bool = False
    reference_price: Decimal | None = None  # an as-of market price per share; None: the earnings-yield check is UNAVAILABLE
    benchmark_yield: Decimal | None = None  # ratio, from config; None: not configured
    benchmark_source: str = ""
    trades: Sequence[TradeEvent] = ()
    trades_comparable: bool = True  # False when a split or bonus changed the share price basis: prices cannot be compared across it


@dataclass(frozen=True)
class CheckResult:
    id: str
    group: str
    status: str
    metrics: tuple[tuple[str, Decimal | None], ...] = ()
    reason: str = ""  # why UNAVAILABLE or FLAG, or a short note; plain English, never a number it does not own
    evidence: tuple[str, ...] = ()  # doc ids of the statements used

    def metric(self, name: str) -> Decimal | None:
        return dict(self.metrics).get(name)

    def to_dict(self) -> dict:
        return {"id": self.id, "group": self.group, "status": self.status, "reason": self.reason, "evidence": list(self.evidence),
                "metrics": {k: None if v is None else format(v, "f") for k, v in self.metrics}}


@dataclass(frozen=True)
class FundamentalAudit:
    as_of: date
    symbol: str
    isin: str
    checks: tuple[CheckResult, ...]
    provenance: dict = field(default_factory=dict)
    schema_version: int = SCHEMA_VERSION

    def counts(self) -> dict[str, int]:
        return {s: sum(1 for c in self.checks if c.status == s) for s in (PASS, FLAG, UNAVAILABLE)}

    def check(self, check_id: str) -> CheckResult:
        return next(c for c in self.checks if c.id == check_id)

    def to_dict(self) -> dict:
        return {"schema_version": self.schema_version, "as_of": self.as_of.isoformat(), "symbol": self.symbol, "isin": self.isin,
                "provenance": self.provenance, "values": {"counts": self.counts(), "checks": [c.to_dict() for c in self.checks]}}


def _div(a: Decimal, b: Decimal) -> Decimal:
    return MONEY_CONTEXT.divide(a, b)


def _annual(inputs: AuditInputs) -> list[Statement]:
    """Annual statements public on or before the as-of day, oldest first. The point-in-time rule lives here."""
    return sorted((s for s in inputs.statements if s.period_kind == ANNUAL and s.filing_date <= inputs.as_of), key=lambda s: s.period_end)


def _have(statements: list[Statement], *names: str) -> list[Statement]:
    return [s for s in statements if all(n in s.lines for n in names)]


def _na(check_id: str, group: str, reason: str) -> CheckResult:
    return CheckResult(check_id, group, UNAVAILABLE, reason=reason)


def _ids(statements: Sequence[Statement]) -> tuple[str, ...]:
    return tuple(s.doc_id for s in statements)


def _years_needed(have: list[Statement], t: Thresholds, what: str) -> str | None:
    if len(have) < t.min_years:
        return f"needs at least {t.min_years} annual years of {what}; {len(have)} available"
    return None


# ---- Graham -------------------------------------------------------------------------------------------------------------------

def earnings_streak(inputs: AuditInputs, t: Thresholds) -> CheckResult:
    have = _have(_annual(inputs), "net_profit")
    if why := _years_needed(have, t, "net profit"):
        return _na("earnings_streak", GRAHAM, why)
    losses = sum(1 for s in have if s.lines["net_profit"] <= _ZERO)
    metrics = (("years_checked", Decimal(len(have))), ("loss_years", Decimal(losses)))
    if losses:
        return CheckResult("earnings_streak", GRAHAM, FLAG, metrics, f"{losses} of {len(have)} annual years show no profit", _ids(have))
    return CheckResult("earnings_streak", GRAHAM, PASS, metrics, "", _ids(have))


def debt_to_equity(inputs: AuditInputs, t: Thresholds) -> CheckResult:
    if inputs.is_financial:
        return _na("debt_to_equity", GRAHAM, NOT_MEANINGFUL_FINANCIAL)
    have = _have(_annual(inputs), "total_debt", "total_equity")
    if not have:
        return _na("debt_to_equity", GRAHAM, "total debt or total equity is not in the ingested statements")
    s = have[-1]
    equity = s.lines["total_equity"]
    if equity <= _ZERO:
        return CheckResult("debt_to_equity", GRAHAM, FLAG, (("debt_to_equity", None),), "equity is not positive", (s.doc_id,))
    ratio = _div(s.lines["total_debt"], equity)
    ok = ratio <= t.max_debt_to_equity
    return CheckResult("debt_to_equity", GRAHAM, PASS if ok else FLAG, (("debt_to_equity", ratio),), "", (s.doc_id,))


def current_ratio(inputs: AuditInputs, t: Thresholds) -> CheckResult:
    if inputs.is_financial:
        return _na("current_ratio", GRAHAM, NOT_MEANINGFUL_FINANCIAL)
    have = _have(_annual(inputs), "current_assets", "current_liabilities")
    if not have:
        return _na("current_ratio", GRAHAM, "current assets or current liabilities are not in the ingested statements")
    s = have[-1]
    if s.lines["current_liabilities"] <= _ZERO:
        return _na("current_ratio", GRAHAM, "current liabilities are not positive, so the ratio is undefined")
    ratio = _div(s.lines["current_assets"], s.lines["current_liabilities"])
    return CheckResult("current_ratio", GRAHAM, PASS if ratio >= t.min_current_ratio else FLAG, (("current_ratio", ratio),), "", (s.doc_id,))


def interest_coverage(inputs: AuditInputs, t: Thresholds) -> CheckResult:
    if inputs.is_financial:
        return _na("interest_coverage", GRAHAM, NOT_MEANINGFUL_FINANCIAL)
    have = _have(_annual(inputs), "ebit", "interest_expense")
    if not have:
        return _na("interest_coverage", GRAHAM, "operating profit or interest expense is not in the ingested statements")
    s = have[-1]
    interest = abs(s.lines["interest_expense"])
    if interest == _ZERO:
        return CheckResult("interest_coverage", GRAHAM, PASS, (("interest_coverage", None),), "no interest expense reported", (s.doc_id,))
    ebit = s.lines["ebit"]
    ratio = _div(ebit, interest)
    ok = ebit > _ZERO and ratio >= t.min_interest_coverage
    return CheckResult("interest_coverage", GRAHAM, PASS if ok else FLAG, (("interest_coverage", ratio),), "", (s.doc_id,))


def earnings_yield(inputs: AuditInputs, t: Thresholds) -> CheckResult:
    if inputs.benchmark_yield is None:
        return _na("earnings_yield", GRAHAM, "no verified 10-year G-Sec yield is configured")
    have = _have(_annual(inputs), "net_profit", "shares_outstanding")
    if not have:
        return _na("earnings_yield", GRAHAM, "net profit or shares outstanding is not in the ingested statements")
    if inputs.reference_price is None or inputs.reference_price <= _ZERO:
        return _na("earnings_yield", GRAHAM, "no market price is available for the as-of day")
    s = have[-1]
    cap = MONEY_CONTEXT.multiply(inputs.reference_price, s.lines["shares_outstanding"])
    if cap <= _ZERO:
        return _na("earnings_yield", GRAHAM, "market value is not positive")
    ey = _div(s.lines["net_profit"], cap)
    metrics = (("earnings_yield", ey), ("benchmark_yield", inputs.benchmark_yield))
    return CheckResult("earnings_yield", GRAHAM, PASS if ey >= inputs.benchmark_yield else FLAG, metrics,
                       "latest annual profit over market value; benchmark: " + (inputs.benchmark_source or "unnamed"), (s.doc_id,))


# ---- Buffett ------------------------------------------------------------------------------------------------------------------

def cash_conversion(inputs: AuditInputs, t: Thresholds) -> CheckResult:
    if inputs.is_financial:
        return _na("cash_conversion", BUFFETT, NOT_MEANINGFUL_FINANCIAL_CASH)
    have = [s for s in _have(_annual(inputs), "net_profit", "operating_cash_flow") if s.lines["net_profit"] > _ZERO]
    if why := _years_needed(have, t, "operating cash flow and positive net profit"):
        return _na("cash_conversion", BUFFETT, why)
    ratios = [_div(s.lines["operating_cash_flow"], s.lines["net_profit"]) for s in have]
    metrics = (("latest_ratio", ratios[-1]), ("lowest_ratio", min(ratios)), ("years_checked", Decimal(len(have))))
    weak = sum(1 for r in ratios if r < t.min_cash_conversion)
    if weak:
        return CheckResult("cash_conversion", BUFFETT, FLAG, metrics, f"{weak} of {len(have)} years turned less profit into cash than the trigger", _ids(have))
    return CheckResult("cash_conversion", BUFFETT, PASS, metrics, "", _ids(have))


def owner_earnings(inputs: AuditInputs, t: Thresholds) -> CheckResult:
    if inputs.is_financial:
        return _na("owner_earnings", BUFFETT, NOT_MEANINGFUL_FINANCIAL_CASH)
    annual = _annual(inputs)
    have = _have(annual, "net_profit", "depreciation", "capex")
    if not have:
        missing = [n for n in ("net_profit", "depreciation", "capex") if not _have(annual, n)]
        return _na("owner_earnings", BUFFETT, f"{', '.join(missing) or 'a required line'} is not in the ingested statements")
    s = have[-1]
    value = s.lines["net_profit"] + s.lines["depreciation"] - abs(s.lines["capex"])
    return CheckResult("owner_earnings", BUFFETT, PASS if value > _ZERO else FLAG, (("owner_earnings", value),),
                       "profit plus depreciation minus capital spending, latest annual year", (s.doc_id,))


def return_consistency(inputs: AuditInputs, t: Thresholds) -> CheckResult:
    annual = _annual(inputs)
    have = [s for s in _have(annual, "net_profit", "total_equity")]
    if why := _years_needed(have, t, "net profit and equity"):
        return _na("return_consistency", BUFFETT, why)
    roes = [None if s.lines["total_equity"] <= _ZERO else _div(s.lines["net_profit"], s.lines["total_equity"]) for s in have]
    roces: list[Decimal] = []
    if not inputs.is_financial:
        for s in _have(annual, "ebit", "total_assets", "current_liabilities"):
            employed = s.lines["total_assets"] - s.lines["current_liabilities"]
            if employed > _ZERO:
                roces.append(_div(s.lines["ebit"], employed))
    known = [r for r in roes if r is not None]
    metrics = (("lowest_roe", min(known) if known else None), ("lowest_roce", min(roces) if roces else None), ("years_checked", Decimal(len(have))))
    if any(r is None for r in roes) or any(r < t.min_roe for r in known) or any(r < t.min_roce for r in roces):
        return CheckResult("return_consistency", BUFFETT, FLAG, metrics, "at least one year fell below the return trigger", _ids(have))
    leverage = debt_to_equity(inputs, t)
    ratio = leverage.metric("debt_to_equity")
    if ratio is not None and ratio > t.max_leverage_for_returns:
        return CheckResult("return_consistency", BUFFETT, FLAG, metrics, "returns met the trigger but with debt above the leverage limit", _ids(have))
    return CheckResult("return_consistency", BUFFETT, PASS, metrics, "", _ids(have))


# ---- governance ---------------------------------------------------------------------------------------------------------------

def filing_freshness(inputs: AuditInputs, t: Thresholds) -> CheckResult:
    annual = _annual(inputs)
    if not annual:
        return _na("filing_freshness", GOVERNANCE, "no annual statement is public yet for the as-of day")
    s = annual[-1]
    days = (inputs.as_of - s.period_end).days
    return CheckResult("filing_freshness", GOVERNANCE, FLAG if days > t.stale_after_days else PASS, (("days_since_period_end", Decimal(days)),),
                       "the latest annual statement is older than the freshness trigger" if days > t.stale_after_days else "", (s.doc_id,))


def growth_divergence(inputs: AuditInputs, t: Thresholds) -> CheckResult:
    if inputs.is_financial:
        return _na("growth_divergence", GOVERNANCE, NOT_MEANINGFUL_FINANCIAL_CASH)
    annual = _annual(inputs)
    if len(annual) < 2:
        return _na("growth_divergence", GOVERNANCE, "needs two annual statements")
    prev, last = annual[-2], annual[-1]
    reasons, tested = [], False
    rev_growth = rec_growth = None
    if "revenue" in prev.lines and "revenue" in last.lines and prev.lines["revenue"] > _ZERO:
        rev_growth = _div(last.lines["revenue"] - prev.lines["revenue"], prev.lines["revenue"])
        if "receivables" in prev.lines and "receivables" in last.lines and prev.lines["receivables"] > _ZERO:
            tested = True
            rec_growth = _div(last.lines["receivables"] - prev.lines["receivables"], prev.lines["receivables"])
            if rec_growth - rev_growth > t.max_receivables_gap:
                reasons.append("receivables grew much faster than revenue")
    if all(n in prev.lines and n in last.lines for n in ("net_profit", "operating_cash_flow")):
        tested = True
        if last.lines["net_profit"] > prev.lines["net_profit"] and last.lines["operating_cash_flow"] < prev.lines["operating_cash_flow"]:
            reasons.append("profit rose while operating cash flow fell")
    if not tested:
        return _na("growth_divergence", GOVERNANCE, "revenue, receivables, profit or cash flow lines are missing for two years")
    metrics = (("revenue_growth", rev_growth), ("receivables_growth", rec_growth))
    return CheckResult("growth_divergence", GOVERNANCE, FLAG if reasons else PASS, metrics, "; ".join(reasons), _ids((prev, last)))


def promoter_pledge(inputs: AuditInputs, t: Thresholds) -> CheckResult:
    return _na("promoter_pledge", GOVERNANCE, "promoter pledge is not ingested")


def auditor_qualification(inputs: AuditInputs, t: Thresholds) -> CheckResult:
    return _na("auditor_qualification", GOVERNANCE, "auditor remarks are not ingested")


# ---- the position against the fundamentals ------------------------------------------------------------------------------------

def position_cross_check(inputs: AuditInputs, t: Thresholds) -> CheckResult:
    """Buys that averaged down (price below the running average cost) while the latest annual statement public that day showed falling
    operating cash flow or rising debt against the year before."""
    if inputs.is_financial:
        return _na("position_cross_check", POSITION, NOT_MEANINGFUL_FINANCIAL_CASH)  # its test uses cash flow and debt
    if not inputs.trades_comparable:
        return _na("position_cross_check", POSITION, "a split or bonus changed the share price basis, so buy prices cannot be compared")
    trades = sorted((x for x in inputs.trades if x.when <= inputs.as_of), key=lambda x: (x.when, x.side != "BUY"))
    qty, avg, first, averaging = _ZERO, _ZERO, None, []
    for x in trades:
        if x.side == "BUY":
            if qty > _ZERO and x.price < avg:
                averaging.append(x)
            total = MONEY_CONTEXT.add(MONEY_CONTEXT.multiply(qty, avg), MONEY_CONTEXT.multiply(x.quantity, x.price))
            qty = MONEY_CONTEXT.add(qty, x.quantity)
            avg = _div(total, qty)
            first = first or x.when
        else:
            qty = max(_ZERO, MONEY_CONTEXT.subtract(qty, x.quantity))
            if qty == _ZERO:
                avg, first = _ZERO, None  # the position closed: the next buy starts a new one
    holding_days = None if first is None else Decimal((inputs.as_of - first).days)
    if not trades:
        return _na("position_cross_check", POSITION, "no trades in the ledger for this holding")
    if not averaging:
        return CheckResult("position_cross_check", POSITION, PASS, (("averaging_down_buys", _ZERO), ("into_deterioration", _ZERO), ("holding_days", holding_days)),
                           "no buy averaged down")
    bad, evaluable, evidence = 0, 0, []
    for buy in averaging:
        known = sorted((s for s in inputs.statements if s.period_kind == ANNUAL and s.filing_date <= buy.when), key=lambda s: s.period_end)
        if len(known) < 2:
            continue
        prev, last = known[-2], known[-1]
        worse = None
        if "operating_cash_flow" in prev.lines and "operating_cash_flow" in last.lines:
            worse = last.lines["operating_cash_flow"] < prev.lines["operating_cash_flow"]
        if "total_debt" in prev.lines and "total_debt" in last.lines:
            worse = bool(worse) or last.lines["total_debt"] > prev.lines["total_debt"]
        if worse is None:
            continue
        evaluable += 1
        evidence += [prev.doc_id, last.doc_id]
        bad += 1 if worse else 0
    metrics = (("averaging_down_buys", Decimal(len(averaging))), ("into_deterioration", Decimal(bad)), ("holding_days", holding_days))
    if evaluable == 0:
        return CheckResult("position_cross_check", POSITION, UNAVAILABLE, metrics, "no statements were public before those buys", ())
    ev = tuple(dict.fromkeys(evidence))
    if bad:
        return CheckResult("position_cross_check", POSITION, FLAG, metrics, f"{bad} averaging-down buy(s) came as cash flow fell or debt rose", ev)
    return CheckResult("position_cross_check", POSITION, PASS, metrics, "no averaging-down buy followed a worsening statement", ev)


CHECKS = (earnings_streak, debt_to_equity, current_ratio, interest_coverage, earnings_yield, cash_conversion, owner_earnings,
          return_consistency, filing_freshness, growth_divergence, promoter_pledge, auditor_qualification, position_cross_check)


def audit(inputs: AuditInputs, thresholds: Thresholds | None = None) -> FundamentalAudit:
    """Run every check. Deterministic: the same inputs give the same result; nothing after `as_of` is read."""
    t = thresholds or Thresholds()
    annual = _annual(inputs)
    provenance = {
        "thresholds": {k: str(v) for k, v in sorted(vars(t).items())},
        "annual_statements_used": [s.doc_id for s in annual],
        "filing_date_basis": sorted({s.filing_date_basis for s in annual}),
        "is_financial": inputs.is_financial,
        "benchmark_source": inputs.benchmark_source,
    }
    return FundamentalAudit(inputs.as_of, inputs.symbol, inputs.isin, tuple(check(inputs, t) for check in CHECKS), provenance)
