"""Feature 020: turn NSE corporate-action records into REVIEWABLE candidates. Stdlib only; no network, no clock (the caller passes
`fetched_at`). Nothing here is applied to a holding: candidates are written to `config/corporate_actions_candidates.toml` and only
entries the owner copies into `ledger_corporate_actions.toml` change quantities.

Only a bonus or a face-value split is representable as a quantity multiplier. A demerger, merger or anything unparseable becomes a
review item (never applied). Dividends, rights and buy-backs do not change quantity and are counted as ignored.
"""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from fractions import Fraction

_ISIN = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")
_BONUS = re.compile(r"bonus[^0-9]*(\d+)\s*:\s*(\d+)", re.IGNORECASE)
_SPLIT = re.compile(r"(?:from\s*)?(?:rs\.?|re\.?|inr)?\s*(\d+(?:\.\d+)?)\s*/?-?\s*per\s*share\s*to\s*(?:rs\.?|re\.?|inr)?\s*(\d+(?:\.\d+)?)", re.IGNORECASE)
_STRUCTURAL = re.compile(r"demerger|de-merger|amalgamation|merger|scheme of arrangement|spin[- ]?off|reduction of capital|consolidation", re.IGNORECASE)
_IGNORED = re.compile(r"dividend|rights|buy[- ]?back|annual general|agm|egm|interest payment|redemption|capital reduction", re.IGNORECASE)
MAX_MULTIPLIER = Decimal("1000")


@dataclass(frozen=True)
class Candidate:
    isin: str
    symbol: str
    ex_date: date
    kind: str  # "bonus" | "split"
    multiplier: Decimal
    subject: str
    source: str
    fetched_at: datetime


@dataclass(frozen=True)
class ReviewItem:
    isin: str
    symbol: str
    ex_date: date | None
    subject: str
    reason: str
    source: str
    fetched_at: datetime


def _date(text: str) -> date | None:
    for fmt in ("%d-%b-%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(text.strip(), fmt).date()
        except ValueError:
            continue
    return None


def _non_terminating(value: Fraction) -> bool:
    """True when the fraction has no exact decimal form (its denominator has a prime factor other than 2 and 5)."""
    d = value.denominator
    for p in (2, 5):
        while d % p == 0:
            d //= p
    return d != 1


def classify(records: Iterable[Mapping[str, object]], *, source: str, fetched_at: datetime) -> tuple[list[Candidate], list[ReviewItem], int]:
    """(candidates, review items, ignored count). Duplicates (same isin, ex_date, kind) are collapsed; output order is deterministic."""
    if fetched_at.tzinfo is None:
        raise ValueError("fetched_at must be timezone-aware")
    found: dict[tuple[str, date, str], Candidate] = {}
    reviews: list[ReviewItem] = []
    ignored = 0
    for rec in records:
        subject = str(rec.get("subject") or rec.get("purpose") or "").strip()
        symbol = str(rec.get("symbol") or "").strip().upper()
        isin = str(rec.get("isin") or "").strip().upper()
        ex = _date(str(rec.get("exDate") or rec.get("ex_date") or ""))
        review = lambda why: reviews.append(ReviewItem(isin, symbol, ex, subject, why, source, fetched_at))  # noqa: E731
        if _STRUCTURAL.search(subject):
            review("structural action: cannot be derived from the ledger; review by hand")
            continue
        bonus, split = _BONUS.search(subject), _SPLIT.search(subject)
        if not (bonus or split):
            if _IGNORED.search(subject) or not subject:
                ignored += 1
            else:
                review("not recognised as a bonus or split; review by hand")
            continue
        if not _ISIN.match(isin):
            review("missing or malformed ISIN")
            continue
        if ex is None:
            review("missing or unreadable ex-date")
            continue
        try:
            if bonus:
                added, held = Fraction(bonus.group(1)), Fraction(bonus.group(2))
                kind, exact = "bonus", (Fraction(1) + added / held if held else Fraction(0))
            else:
                old, new = Fraction(split.group(1)), Fraction(split.group(2))
                kind, exact = "split", (old / new if new else Fraction(0))
        except (InvalidOperation, ValueError):
            review("unreadable ratio")
            continue
        if _non_terminating(exact):  # e.g. 4/3: a rounded decimal would silently change quantities
            review(f"ratio {exact.numerator}/{exact.denominator} is not an exact decimal multiplier; review by hand")
            continue
        mult = (Decimal(exact.numerator) / Decimal(exact.denominator)).normalize()
        if mult <= 1 or mult > MAX_MULTIPLIER:
            review(f"ratio gives a multiplier of {mult}, outside the range (1, {MAX_MULTIPLIER}]")
            continue
        found[(isin, ex, kind)] = Candidate(isin, symbol, ex, kind, mult, subject, source, fetched_at)
    return [found[k] for k in sorted(found)], sorted(reviews, key=lambda r: (r.isin, r.ex_date or date.min, r.subject)), ignored


def _plain(multiplier: Decimal) -> str:
    text = format(multiplier, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def render_toml(candidates: list[Candidate], reviews: list[ReviewItem], *, ignored: int) -> str:
    """The candidates file. Never applied: the header says so and entries use `[[candidate]]`, a table the fold does not read."""
    q = lambda s: '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'  # noqa: E731
    out = ["# Corporate-action CANDIDATES fetched from a public source. NOT APPLIED to any holding.",
           "# To apply one, copy it into ledger_corporate_actions.toml as an [[action]] (isin, ex_date, kind, multiplier) after checking it",
           "# against the exchange announcement. Demergers and mergers cannot be represented and are listed under [[review]] only.",
           f"# {len(candidates)} candidate(s), {len(reviews)} review item(s), {ignored} record(s) that do not change quantity.", ""]
    for c in candidates:
        out += ["[[candidate]]", f"isin = {q(c.isin)}", f"symbol = {q(c.symbol)}", f"ex_date = {q(c.ex_date.isoformat())}", f"kind = {q(c.kind)}",
                f"multiplier = {q(_plain(c.multiplier))}", f"subject = {q(c.subject)}", f"source = {q(c.source)}",
                f"fetched_at = {q(c.fetched_at.isoformat())}", ""]
    for r in reviews:
        out += ["[[review]]", f"isin = {q(r.isin)}", f"symbol = {q(r.symbol)}", f"ex_date = {q(r.ex_date.isoformat() if r.ex_date else '')}",
                f"subject = {q(r.subject)}", f"reason = {q(r.reason)}", f"source = {q(r.source)}", f"fetched_at = {q(r.fetched_at.isoformat())}", ""]
    return "\n".join(out)
