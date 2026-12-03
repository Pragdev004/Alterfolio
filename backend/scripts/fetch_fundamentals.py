"""Fetch financial statements for the universe and Nifty 50 ISINs into backend/data/reference/fundamentals/ (gitignored).

Usage (from backend/):  python scripts/fetch_fundamentals.py [--out DIR] [--pair SYMBOL:ISIN ...] [--limit N] [--ingest-chunks]

Statements come from yfinance (period ends only, so filing dates are ASSUMED: period end + 60 days quarterly / 90 annual) and are
upgraded to the EXCHANGE filing date when NSE published a filing for that period end (jugaad-data). The basis is stored on every
record. A symbol that fails is reported and skipped; nothing is estimated. --ingest-chunks also embeds one dated passage per record
into the retrieval index (needs ALTERFOLIO_DATABASE_URL and a running Ollama embedding model). Never run by tests (network).
"""

import argparse
import csv
import io
import sys
import time
import tomllib
from datetime import date, datetime, time as day_start, timezone
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.providers.fundamentals.yfinance_adapter import YFinanceSource  # noqa: E402
from app.providers.fundamentals.port import FundamentalsError  # noqa: E402
from app.domain.retrieval import ChunkInput  # noqa: E402
from app.domain.timezones import IST  # noqa: E402
from app.services.fundamentals_store import FundamentalsStore, apply_exchange_dates, passage_text  # noqa: E402

CONFIG, REFERENCE = BACKEND / "config", BACKEND / "data" / "reference"
DEFAULT_OUT = REFERENCE / "fundamentals"


def to_chunk_inputs(records) -> list[ChunkInput]:
    """One dated passage per record for the retrieval index. `published_at` is the start of the filing day (IST), so a passage is
    eligible exactly when its filing date is on or before the as-of day. Deterministic: the same records give the same chunks."""
    return [ChunkInput(source_id=f"statement:{r.isin}:{r.doc_id}", chunk_index=0, text=passage_text(r),
                       published_at=datetime.combine(r.filing_date, day_start.min, tzinfo=IST)) for r in records]


def targets(config_dir: Path, reference_dir: Path, pairs: list[str]) -> dict[str, str]:
    """ISIN -> symbol from the universe file, the newest Nifty 50 file and explicit SYMBOL:ISIN pairs."""
    found: dict[str, str] = {}
    universe = config_dir / "analysis_universe.toml"
    if universe.exists():
        for row in tomllib.loads(universe.read_text(encoding="utf-8")).get("instrument", []):
            if row.get("isin") and row.get("symbol"):
                found[str(row["isin"]).upper()] = str(row["symbol"]).upper()
    files = sorted(reference_dir.glob("ind_nifty50list_*.csv")) if reference_dir.exists() else []
    if files:
        for r in csv.DictReader(io.StringIO(files[-1].read_text(encoding="utf-8-sig"))):
            if r.get("ISIN Code") and r.get("Symbol"):
                found[r["ISIN Code"].strip().upper()] = r["Symbol"].strip().upper()
    for pair in pairs:
        symbol, _, isin = pair.partition(":")
        if symbol and len(isin) == 12:
            found[isin.upper()] = symbol.upper()
    return found


def _day(text: str) -> date | None:
    for fmt in ("%d-%b-%Y %H:%M:%S", "%d-%b-%Y"):
        try:
            return datetime.strptime(text.strip().title() if "-" in text else text, fmt).date()
        except ValueError:
            continue
    return None


def exchange_filings(symbol: str) -> list[dict]:
    """NSE integrated-filing results for a symbol as [{period_end, broadcast_date}]. Empty on any failure (the basis then stays ASSUMED_LAG)."""
    try:
        from jugaad_data.nse import NSELive  # noqa: PLC0415

        rows = (NSELive().integrated_filing_financials(index="equities", symbol=symbol, size=60) or {}).get("data", [])
    except Exception:
        return []
    out = []
    for row in rows:
        pe, bd = _day(str(row.get("qe_Date", ""))), _day(str(row.get("broadcast_Date", "")))
        if pe and bd:
            out.append({"period_end": pe, "broadcast_date": bd})
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--pair", nargs="+", default=[], help="SYMBOL:ISIN, in addition to the universe and the Nifty 50 file")
    ap.add_argument("--limit", type=int, default=0, help="stop after N symbols (0 = all)")
    ap.add_argument("--ingest-chunks", action="store_true")
    args = ap.parse_args(argv)
    wanted = targets(CONFIG, REFERENCE, args.pair)
    if not wanted:
        print("FAIL no targets: fetch the Nifty 50 file first or pass --pair SYMBOL:ISIN", file=sys.stderr)
        return 1
    store, source, failed, written = FundamentalsStore(args.out), YFinanceSource(), 0, []
    for n, (isin, symbol) in enumerate(sorted(wanted.items(), key=lambda kv: kv[1])):
        if args.limit and n >= args.limit:
            break
        try:
            records = list(source.fetch(symbol, isin))
            if not records:
                raise FundamentalsError("no statements returned")
            records = apply_exchange_dates(records, exchange_filings(symbol))
            store.write(isin, records, fetched_at=datetime.now(timezone.utc))
            written.append((isin, records))
            exch = sum(1 for r in records if r.filing_date_basis == "EXCHANGE")
            print(f"ok   {symbol} {isin}: {len(records)} record(s), {exch} with an exchange filing date")
        except FundamentalsError as exc:
            failed += 1
            print(f"FAIL {symbol}: {exc}", file=sys.stderr)
        time.sleep(1.0)  # be gentle with the sources
    if args.ingest_chunks and written:
        failed += ingest(written)
    return 1 if failed and not written else 0


def ingest(written) -> int:
    import os  # noqa: PLC0415

    from app.config import Settings  # noqa: PLC0415
    from app.db.session import make_session_factory  # noqa: PLC0415
    from app.providers.embedding.ollama import OllamaEmbedder  # noqa: PLC0415
    from app.services.retrieval import RetrievalService  # noqa: PLC0415

    settings = Settings()
    if not settings.database_url:
        print("FAIL ingest-chunks: ALTERFOLIO_DATABASE_URL is not set", file=sys.stderr)
        return 1
    factory = make_session_factory(settings.database_url)
    embedder = OllamaEmbedder(base_url=os.environ.get("AI_OLLAMA_URL", "http://localhost:11434"))
    bad = 0
    with factory() as session:
        service = RetrievalService.for_session(session, embedder, clock=lambda: datetime.now(timezone.utc))
        for isin, records in written:
            out = service.ingest(user_id=settings.user_id, chunks=to_chunk_inputs(records))
            if hasattr(out, "reason"):
                bad += 1
                print(f"FAIL ingest {isin}: {out.reason}", file=sys.stderr)
            else:
                print(f"ok   ingested passages for {isin}")
    return bad


if __name__ == "__main__":
    raise SystemExit(main())
