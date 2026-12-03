"""Feature 020: the financial-statement source port. Stdlib and `app.domain` only; yfinance lives behind it.

A record is one reporting period of one company: raw statement lines as exact Decimals (whole rupees as reported), never ratios.
`filing_date` is when the figures count as public. `filing_date_basis` says how that date was obtained and is never hidden:
EXCHANGE (published by the exchange) or ASSUMED_LAG (period end plus a conservative lag, because the source gives period ends only).
"""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Protocol

EXCHANGE = "EXCHANGE"
ASSUMED_LAG = "ASSUMED_LAG"
BASES = (EXCHANGE, ASSUMED_LAG)
ANNUAL, QUARTERLY = "ANNUAL", "QUARTERLY"
PERIOD_KINDS = (ANNUAL, QUARTERLY)
LAG_DAYS = {QUARTERLY: 60, ANNUAL: 90}  # conservative: SEBI allows 45 days for quarters and 60 for the year; a margin is added

# The only statement lines kept (Decimal strings in rupees). Unknown lines are dropped, never guessed.
METRICS = (
    "revenue", "net_profit", "ebit", "interest_expense", "depreciation", "operating_cash_flow", "capex",
    "total_debt", "total_equity", "current_assets", "current_liabilities", "receivables", "total_assets", "shares_outstanding",
)


def assumed_filing_date(period_end: date, period_kind: str, lag_days: dict[str, int] | None = None) -> date:
    """When a period's figures are treated as public if the exchange date is unknown: period end plus the lag for that kind."""
    return period_end + timedelta(days=(lag_days or LAG_DAYS)[period_kind])


class FundamentalsError(Exception):
    """A source could not be read. Fixed text; never file content."""


@dataclass(frozen=True)
class FinancialRecord:
    isin: str
    symbol: str
    period_end: date
    period_kind: str  # ANNUAL or QUARTERLY
    filing_date: date
    filing_date_basis: str  # EXCHANGE or ASSUMED_LAG
    source: str  # e.g. "yfinance"
    doc_id: str  # stable id, e.g. "RELIANCE:ANNUAL:2026-03-31"
    metrics: dict[str, Decimal]  # only keys in METRICS; a missing line is absent, never zero

    def __post_init__(self) -> None:
        if self.period_kind not in PERIOD_KINDS:
            raise ValueError(f"unknown period kind {self.period_kind!r}")
        if self.filing_date_basis not in BASES:
            raise ValueError(f"unknown filing date basis {self.filing_date_basis!r}")
        if self.filing_date < self.period_end:
            raise ValueError("a filing cannot predate the end of its period")
        unknown = set(self.metrics) - set(METRICS)
        if unknown:
            raise ValueError(f"unknown metric(s) {sorted(unknown)}")
        for name, value in self.metrics.items():
            if not isinstance(value, Decimal) or not value.is_finite():
                raise ValueError(f"metric {name} is not a finite Decimal")


class FundamentalsSource(Protocol):
    def fetch(self, symbol: str, isin: str) -> tuple[FinancialRecord, ...]: ...
