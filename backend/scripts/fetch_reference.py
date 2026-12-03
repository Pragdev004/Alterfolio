"""Download the niftyindices constituent lists used by Feature 014 into backend/data/reference/ (gitignored).

Usage (from backend/):  python scripts/fetch_reference.py [--out DIR] [--date YYYY-MM-DD] [--only nifty50 niftybank ...]

Files are written as ind_<index>list_<date>.csv, the name `services/reference_files.py` requires. A download is accepted
only if it parses as CSV with the columns the loader needs; nothing is written otherwise. Never run by tests (no network).
Scheduled refresh: run this from cron / a CI schedule, then re-run the analysis; the loaders pick the newest dated file.
"""

import argparse
import csv
import io
import sys
import urllib.request
from datetime import date
from pathlib import Path

BASE_URL = "https://niftyindices.com/IndexConstituent/ind_{name}list.csv"
INDICES = ("nifty50", "niftybank", "niftypsubank", "niftyit", "niftyenergy", "niftyfmcg")
REQUIRED = ("company name", "industry", "symbol", "isin code")
DEFAULT_OUT = Path(__file__).resolve().parents[1] / "data" / "reference"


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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--date", type=date.fromisoformat, default=None, help="file-name date (default: today)")
    ap.add_argument("--only", nargs="+", choices=INDICES, default=list(INDICES))
    args = ap.parse_args(argv)
    stamp = args.date or date.today()
    failed = 0
    for name in args.only:
        try:
            print(f"ok   {fetch(name, args.out, stamp)}")
        except Exception as exc:  # report per index, keep going
            failed += 1
            print(f"FAIL {name}: {exc}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
