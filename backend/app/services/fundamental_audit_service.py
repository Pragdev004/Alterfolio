"""Feature 021: runs the pure Graham-Buffett audit for the user's held positions. Reads the user's own ledger (user-scoped), the
point-in-time statement store and the sector map; the audit itself is `quant/fundamental_audit.py`. No clock: `as_of` is passed in."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID

from app.domain.timezones import IST
from app.quant.fundamental_audit import AuditInputs, FundamentalAudit, Statement, Thresholds, TradeEvent, audit
from app.services.benchmarks_config import BenchmarkConfig
from app.services.fundamentals_store import FundamentalsStore
from app.services.holdings import fold_ledger
from app.services.ledger import LedgerService
from app.services.sector_map import SectorMap


@dataclass(frozen=True)
class Citation:
    doc_id: str
    period_end: date
    filing_date: date
    basis: str  # EXCHANGE or ASSUMED_LAG


@dataclass(frozen=True)
class HoldingAudit:
    symbol: str
    isin: str
    name: str | None
    audit: FundamentalAudit
    has_statements: bool  # at least one annual statement was public on the as-of day
    sector_known: bool  # False: the industry is not in the reference files, so a bank would not be recognised
    citations: tuple[Citation, ...]  # the annual statements public on the as-of day


def _end_of_day(day: date) -> datetime:
    return datetime.combine(day, time.max, tzinfo=IST)


class FundamentalAuditService:
    def __init__(self, ledger: LedgerService, store: FundamentalsStore, *, sector_map: SectorMap | None = None,
                 benchmark: BenchmarkConfig | None = None, price_for: Callable[[str, date], Decimal | None] | None = None,
                 thresholds: Thresholds | None = None) -> None:
        self._ledger, self._store, self._sector, self._benchmark = ledger, store, sector_map, benchmark or BenchmarkConfig(None, "", None)
        self._price_for, self._thresholds = price_for, thresholds

    def audit_holdings(self, *, user_id: UUID, as_of: date, isins: frozenset[str] | None = None) -> list[HoldingAudit]:
        """One audit per held ISIN at the end of the as-of day (IST). Sorted by symbol. `isins` narrows to those holdings."""
        cutoff = _end_of_day(as_of)
        entries = [e for e in self._ledger.entries(user_id=user_id) if e.trade_timestamp <= cutoff]
        summary = fold_ledger(entries, cutoff, self._ledger.corporate_actions, strict=False)
        out = []
        for h in summary.holdings:
            isin = h.key.isin
            if not isin or (isins is not None and isin not in isins) or h.quantity <= 0:
                continue
            symbol = h.listings[0].symbol
            trades = tuple(TradeEvent(e.trade_timestamp.astimezone(IST).date(), e.side.value, e.quantity, e.price_per_unit)
                           for e in entries if e.isin == isin)
            out.append(self._one(symbol, isin, h.name, as_of, trades))
        return sorted(out, key=lambda a: a.symbol)

    def _one(self, symbol: str, isin: str, name: str | None, as_of: date, trades: tuple[TradeEvent, ...]) -> HoldingAudit:
        records = self._store.records_as_of(isin, as_of)
        statements = tuple(Statement(r.period_end, r.period_kind, r.filing_date, r.filing_date_basis, r.doc_id, dict(r.metrics)) for r in records)
        entry = self._sector.entries.get(isin) if self._sector else None
        is_financial = bool(entry and "financial" in entry.industry.lower())
        comparable = not any(a.isin == isin and a.ex_date <= as_of for a in self._ledger.corporate_actions)
        benchmark = self._benchmark.gsec_10y_yield
        price = self._price_for(symbol, as_of) if (self._price_for and benchmark is not None) else None  # a price is fetched only if it can matter
        result = audit(AuditInputs(symbol, isin, as_of, statements, is_financial=is_financial, reference_price=price, benchmark_yield=benchmark,
                                   benchmark_source=self._benchmark.source, trades=trades, trades_comparable=comparable), self._thresholds)
        annual = sorted((r for r in records if r.period_kind == "ANNUAL"), key=lambda r: r.period_end)
        return HoldingAudit(symbol, isin, name, result, bool(annual), entry is not None,
                            tuple(Citation(r.doc_id, r.period_end, r.filing_date, r.filing_date_basis) for r in annual))
