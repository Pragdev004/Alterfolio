"""Feature 020: file-backed store of financial-statement records, point-in-time. Stdlib only; no clock, no network.

One JSON file per ISIN under the store directory (gitignored reference data, like the niftyindices files). Reads never return a
record whose `filing_date` is after the as-of day (zero look-ahead). Absence is explicit: no file means no records, and the caller
says "No verified filings ingested for this ISIN yet" rather than guessing.
"""

import json
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

from app.providers.fundamentals.port import ASSUMED_LAG, EXCHANGE, FinancialRecord, assumed_filing_date  # noqa: F401

NONE_INGESTED = "No verified filings ingested for this ISIN yet"
_FIELDS = ("isin", "symbol", "period_end", "period_kind", "filing_date", "filing_date_basis", "source", "doc_id", "metrics")


class FundamentalsStoreError(ValueError):
    """A store file is malformed. Loud, with the file name; never repaired."""


def apply_exchange_dates(records: list[FinancialRecord], exchange_filings: list[dict]) -> list[FinancialRecord]:
    """Upgrade a record to EXCHANGE basis when the exchange published a filing for that period end.

    `exchange_filings`: dicts with `period_end` (date) and `broadcast_date` (date), original filings only. The EARLIEST broadcast for
    a period end is used. An exchange date that precedes the period end is ignored (bad data), never trusted."""
    earliest: dict[date, date] = {}
    for f in exchange_filings:
        pe, bd = f.get("period_end"), f.get("broadcast_date")
        if isinstance(pe, date) and isinstance(bd, date) and bd >= pe:
            earliest[pe] = min(bd, earliest.get(pe, bd))
    out = []
    for r in records:
        if r.period_end in earliest and r.filing_date_basis == ASSUMED_LAG:
            r = FinancialRecord(r.isin, r.symbol, r.period_end, r.period_kind, earliest[r.period_end], EXCHANGE, r.source, r.doc_id, r.metrics)
        out.append(r)
    return out


def _to_json(r: FinancialRecord) -> dict:
    return {"isin": r.isin, "symbol": r.symbol, "period_end": r.period_end.isoformat(), "period_kind": r.period_kind,
            "filing_date": r.filing_date.isoformat(), "filing_date_basis": r.filing_date_basis, "source": r.source, "doc_id": r.doc_id,
            "metrics": {k: format(v, "f") for k, v in sorted(r.metrics.items())}}


def _from_json(raw: dict, name: str) -> FinancialRecord:
    missing = [f for f in _FIELDS if f not in raw]
    if missing:
        raise FundamentalsStoreError(f"{name}: record lacks {missing}")
    try:
        return FinancialRecord(raw["isin"], raw["symbol"], date.fromisoformat(raw["period_end"]), raw["period_kind"],
                               date.fromisoformat(raw["filing_date"]), raw["filing_date_basis"], raw["source"], raw["doc_id"],
                               {k: Decimal(v) for k, v in raw["metrics"].items()})
    except (ValueError, TypeError, ArithmeticError) as exc:
        raise FundamentalsStoreError(f"{name}: unreadable record ({type(exc).__name__})") from None


class FundamentalsStore:
    def __init__(self, directory: Path) -> None:
        self._dir = Path(directory)

    def _path(self, isin: str) -> Path:
        if not (isin.isalnum() and len(isin) == 12):  # a file name made only of a validated ISIN: no path tricks
            raise ValueError("not an ISIN")
        return self._dir / f"{isin}.json"

    def write(self, isin: str, records: list[FinancialRecord], *, fetched_at: datetime) -> Path:
        """Replace the file for one ISIN (the whole history is refetched each time). `fetched_at` must be timezone-aware."""
        if fetched_at.tzinfo is None:
            raise ValueError("fetched_at must be timezone-aware")
        if any(r.isin != isin for r in records):
            raise ValueError("a record belongs to a different ISIN")
        self._dir.mkdir(parents=True, exist_ok=True)
        body = {"isin": isin, "fetched_at": fetched_at.astimezone(timezone.utc).isoformat(),
                "records": [_to_json(r) for r in sorted(records, key=lambda r: (r.period_end, r.period_kind))]}
        path = self._path(isin)
        path.write_text(json.dumps(body, indent=1, sort_keys=True), encoding="utf-8")
        return path

    def all_records(self, isin: str) -> list[FinancialRecord]:
        path = self._path(isin)
        if not path.exists():
            return []
        try:
            body = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            raise FundamentalsStoreError(f"{path.name}: not valid JSON") from None
        return [_from_json(r, path.name) for r in body.get("records", [])]

    def records_as_of(self, isin: str, as_of: date) -> list[FinancialRecord]:
        """Records public on or before `as_of` (filing_date <= as_of), oldest period first."""
        return [r for r in self.all_records(isin) if r.filing_date <= as_of]

    def fetched_at(self, isin: str) -> datetime | None:
        path = self._path(isin)
        if not path.exists():
            return None
        return datetime.fromisoformat(json.loads(path.read_text(encoding="utf-8"))["fetched_at"])


def passage_text(r: FinancialRecord) -> str:
    """A deterministic summary of one record, written for citation. Numbers appear as plain whole-rupee integers."""
    parts = ", ".join(f"{k.replace('_', ' ')} {format(v, 'f')}" for k, v in sorted(r.metrics.items()))
    basis = ("filing date published by the exchange" if r.filing_date_basis == EXCHANGE
             else "filing date assumed as period end plus a fixed lag, not published")
    return (f"{r.symbol} {r.period_kind.lower()} statement for the period ended {r.period_end.isoformat()} "
            f"(public from {r.filing_date.isoformat()}; {basis}). Figures in rupees as reported: {parts}.")

