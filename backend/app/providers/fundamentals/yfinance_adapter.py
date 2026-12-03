"""Feature 020: the one place that knows yfinance (Apache-2.0, unofficial Yahoo scraping, optional extra `ingest`).

It returns statement lines per reporting period and nothing else. Yahoo gives period ends, not filing dates, so every record is
tagged ASSUMED_LAG here; a script may upgrade it to EXCHANGE from published filings. A failure is a `FundamentalsError` with fixed
text: the caller reports "Unavailable", never an estimate.
"""

from datetime import date
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation

from app.providers.fundamentals.port import (ANNUAL, ASSUMED_LAG, METRICS, QUARTERLY, FinancialRecord, FundamentalsError, assumed_filing_date)

# metric -> (statement, candidate row labels in order of preference). Capital expenditure is reported negative: stored as a positive outflow.
LINES: dict[str, tuple[str, tuple[str, ...]]] = {
    "revenue": ("income", ("Total Revenue", "Operating Revenue")),
    "net_profit": ("income", ("Net Income", "Net Income Common Stockholders")),
    "ebit": ("income", ("EBIT", "Operating Income")),
    "interest_expense": ("income", ("Interest Expense",)),
    "depreciation": ("cashflow", ("Depreciation And Amortization", "Depreciation Amortization Depletion", "Depreciation")),
    "operating_cash_flow": ("cashflow", ("Operating Cash Flow", "Cash Flow From Continuing Operating Activities")),
    "capex": ("cashflow", ("Capital Expenditure", "Purchase Of PPE")),
    "total_debt": ("balance", ("Total Debt",)),
    "total_equity": ("balance", ("Stockholders Equity", "Common Stock Equity")),
    "current_assets": ("balance", ("Current Assets",)),
    "current_liabilities": ("balance", ("Current Liabilities",)),
    "receivables": ("balance", ("Accounts Receivable", "Receivables")),
    "total_assets": ("balance", ("Total Assets",)),
    "shares_outstanding": ("balance", ("Ordinary Shares Number", "Share Issued")),
}
assert set(LINES) == set(METRICS)
_ONE = Decimal(1)


def to_rupees(value) -> Decimal | None:
    """A float or numpy number -> whole rupees via its decimal string (one explicit rounding rule: half-even). NaN, inf, junk: None."""
    if value is None or isinstance(value, bool):
        return None
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        return None
    return number.quantize(_ONE, rounding=ROUND_HALF_EVEN) if number.is_finite() else None


def _day(label) -> date | None:
    try:
        return label.date() if hasattr(label, "date") else date.fromisoformat(str(label)[:10])
    except ValueError:
        return None


def build_records(symbol: str, isin: str, frames: dict[str, object | None], period_kind: str, *, source: str = "yfinance") -> list[FinancialRecord]:
    """`frames`: DataFrames keyed income / cashflow / balance (columns = period ends, rows = line labels). Pure; no network.

    A period needs at least one known line. Lines absent for a period are left out (never zero)."""
    periods: dict[date, dict[str, Decimal]] = {}
    for metric, (statement, labels) in LINES.items():
        frame = frames.get(statement)
        if frame is None or getattr(frame, "empty", True):
            continue
        label = next((lab for lab in labels if lab in frame.index), None)
        if label is None:
            continue
        for column in frame.columns:
            end = _day(column)
            amount = to_rupees(frame.at[label, column])
            if end is None or amount is None:
                continue
            periods.setdefault(end, {})[metric] = abs(amount) if metric == "capex" else amount
    out = []
    for end, metrics in sorted(periods.items()):
        out.append(FinancialRecord(isin, symbol, end, period_kind, assumed_filing_date(end, period_kind), ASSUMED_LAG, source,
                                   f"{symbol}:{period_kind}:{end.isoformat()}", metrics))
    return out


class YFinanceSource:
    def fetch(self, symbol: str, isin: str) -> tuple[FinancialRecord, ...]:
        try:
            import yfinance as yf  # noqa: PLC0415 (optional dependency)
        except ImportError:
            raise FundamentalsError("fundamentals need the optional `ingest` extra") from None
        try:
            ticker = yf.Ticker(f"{symbol}.NS")
            annual = build_records(symbol, isin, {"income": ticker.financials, "cashflow": ticker.cashflow, "balance": ticker.balance_sheet}, ANNUAL)
            quarterly = build_records(symbol, isin, {"income": ticker.quarterly_financials, "cashflow": ticker.quarterly_cashflow,
                                                     "balance": ticker.quarterly_balance_sheet}, QUARTERLY)
        except Exception:  # network, rate limit, schema change: fixed text, no chaining (the cause may quote a response body)
            raise FundamentalsError(f"could not read statements for {symbol}") from None
        return tuple(annual + quarterly)
