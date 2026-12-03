"""Download the niftyindices constituent lists used by Feature 014 into backend/data/reference/ (gitignored).

Usage (from backend/):  python scripts/fetch_reference.py [--out DIR] [--date YYYY-MM-DD] [--only nifty50 niftybank ...]
                        [--corporate-actions [--from-date D] [--to-date D] [--isin ISIN ...]] [--index-bars [--from-date D]]

--corporate-actions fetches NSE corporate actions (jugaad-data, scripts only) for the universe and Nifty 50 ISINs and writes
config/corporate_actions_candidates.toml: candidates NOT applied to any holding; copy an entry into ledger_corporate_actions.toml
after checking it. --index-bars writes the Nifty 50 index daily bars next to the constituent files.

Files are written as ind_<index>list_<date>.csv, the name `services/reference_files.py` requires. A download is accepted
only if it parses as CSV with the columns the loader needs; nothing is written otherwise. Never run by tests (no network).
Scheduled refresh: run this from cron / a CI schedule, then re-run the analysis; the loaders pick the newest dated file.
"""

import argparse
import csv
import io
import sys
import tomllib
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

BASE_URL = "https://niftyindices.com/IndexConstituent/ind_{name}list.csv"
INDICES = ("nifty50", "niftybank", "niftypsubank", "niftyit", "niftyenergy", "niftyfmcg")
REQUIRED = ("company name", "industry", "symbol", "isin code")
DEFAULT_OUT = Path(__file__).resolve().parents[1] / "data" / "reference"
CONFIG = Path(__file__).resolve().parents[1] / "config"
CANDIDATES_FILE = CONFIG / "corporate_actions_candidates.toml"
NSE_SOURCE = "nse:corporate-actions via jugaad-data"


def validate(raw: bytes, name: str) -> None:
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    if not rows:
        raise ValueError(f"{name}: empty download")
    header = {h.strip().lower() for h in rows[0]}
    missing = [c for c in REQUIRED if c not in header]
    if missing:
        raise ValueError(f"{name}: missing column(s) {missing}; got {sorted(header)}")
    if len(rows) < 2:
        raise ValueError(f"{name}: no data rows")


def fetch(name: str, out_dir: Path, stamp: date) -> Path:
    req = urllib.request.Request(BASE_URL.format(name=name), headers={"User-Agent": "alterfolio-reference-fetch"})
    with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 (fixed https URL)
        raw = resp.read()
    validate(raw, name)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"ind_{name}list_{stamp.isoformat()}.csv"
    path.write_bytes(raw)
    return path


def target_isins(config_dir: Path, reference_dir: Path, extra: list[str]) -> set[str]:
    """Universe ISINs, the newest Nifty 50 file's ISINs, and any given explicitly."""
    found = {i.strip().upper() for i in extra}
    universe = config_dir / "analysis_universe.toml"
    if universe.exists():
        found |= {str(x["isin"]).upper() for x in tomllib.loads(universe.read_text(encoding="utf-8")).get("instrument", []) if x.get("isin")}
    files = sorted(reference_dir.glob("ind_nifty50list_*.csv")) if reference_dir.exists() else []
    if files:
        rows = list(csv.DictReader(io.StringIO(files[-1].read_text(encoding="utf-8-sig"))))
        found |= {r.get("ISIN Code", "").strip().upper() for r in rows if r.get("ISIN Code")}
    return {i for i in found if i}


def select_records(records: list[dict], isins: set[str]) -> list[dict]:
    """Only records for the wanted ISINs. A record without an ISIN is dropped: it cannot be tied to a holding."""
    return [r for r in records if str(r.get("isin") or "").strip().upper() in isins]


def fetch_corporate_actions(start: date, end: date) -> list[dict]:
    """Raw NSE records, one request per year (NSE rejects very long windows). jugaad-data is imported here only."""
    from jugaad_data.nse import NSELive  # noqa: PLC0415 (optional `ingest` extra; tests never reach this)

    live, out, year_start = NSELive(), [], start
    while year_start <= end:
        year_end = min(end, date(year_start.year, 12, 31))
        out += live.corporate_actions(segment="equities", from_date=year_start, to_date=year_end) or []
        year_start = year_end + timedelta(days=1)
    return out


def write_candidates(args, stamp: date) -> int:
    from app.services.corporate_actions_candidates import classify, render_toml  # noqa: PLC0415

    isins = target_isins(CONFIG, args.out, args.isin or [])
    if not isins:
        print("FAIL corporate actions: no ISINs (fetch the Nifty 50 file first or pass --isin)", file=sys.stderr)
        return 1
    start = args.from_date or date(stamp.year - 5, stamp.month, 1)
    try:
        records = fetch_corporate_actions(start, args.to_date or stamp)
    except Exception as exc:  # NSE blocks automated clients at times; nothing is written then
        print(f"FAIL corporate actions: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    cands, reviews, ignored = classify(select_records(records, isins), source=NSE_SOURCE, fetched_at=datetime.now(timezone.utc))
    CANDIDATES_FILE.write_text(render_toml(cands, reviews, ignored=ignored), encoding="utf-8")
    print(f"ok   {CANDIDATES_FILE}: {len(cands)} candidate(s), {len(reviews)} to review, {ignored} not quantity-changing")
    return 0


def write_index_bars(args, stamp: date) -> int:
    try:
        from jugaad_data.nse import index_df  # noqa: PLC0415

        frame = index_df("NIFTY 50", args.from_date or date(stamp.year - 2, stamp.month, 1), args.to_date or stamp)
    except Exception as exc:
        print(f"FAIL index bars: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    if frame is None or len(frame) == 0:
        print("FAIL index bars: NSE returned no rows", file=sys.stderr)
        return 1
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / f"nifty50_bars_{stamp.isoformat()}.csv"
    frame.to_csv(path, index=False)
    print(f"ok   {path}: {len(frame)} row(s)")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--date", type=date.fromisoformat, default=None, help="file-name date (default: today)")
    ap.add_argument("--only", nargs="+", choices=INDICES, default=list(INDICES))
    ap.add_argument("--corporate-actions", action="store_true", help="write config/corporate_actions_candidates.toml (not applied)")
    ap.add_argument("--index-bars", action="store_true", help="write the Nifty 50 index daily bars")
    ap.add_argument("--from-date", type=date.fromisoformat, default=None)
    ap.add_argument("--to-date", type=date.fromisoformat, default=None)
    ap.add_argument("--isin", nargs="+", default=None, help="extra ISINs for --corporate-actions")
    args = ap.parse_args(argv)
    stamp = args.date or date.today()
    failed = 0
    for name in args.only:
        try:
            print(f"ok   {fetch(name, args.out, stamp)}")
        except Exception as exc:  # report per index, keep going
            failed += 1
            print(f"FAIL {name}: {exc}", file=sys.stderr)
    if args.corporate_actions:
        failed += write_candidates(args, stamp)
    if args.index_bars:
        failed += write_index_bars(args, stamp)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
