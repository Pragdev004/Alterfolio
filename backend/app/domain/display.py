"""Display formatting (presentation only), stdlib only: INR with Indian grouping, percentages, prices, plain decimals, IST dates.

Rounding happens here and nowhere else (ROUND_HALF_EVEN); facts, fingerprints and stored values stay exact. A missing value is
the word "Unavailable" with a reason, never a formatted zero. Spec: docs/specs/013a-analysis-read-api.md section 4.
"""

import re
from datetime import date, datetime
from decimal import ROUND_HALF_EVEN, Decimal

from app.domain.timezones import IST

UNAVAILABLE = "Unavailable"
_TWO = Decimal("0.01")
_FOUR = Decimal("0.0001")
_HUNDRED = Decimal(100)
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_ONE = Decimal(1)
_KINDS = ("inr", "inr_lower_bound", "price", "ratio", "ratio_fees_excluded", "percentile", "count", "plain")
_NOTES = {"inr_lower_bound": " (lower bound)", "ratio_fees_excluded": " (fees excluded)"}


MINUS = "\u2212"  # a true minus sign (U+2212), never the hyphen-minus, in every figure shown to people


def _minus(text: str) -> str:
    return MINUS + text[1:] if text.startswith("-") else text


def _q(d: Decimal) -> Decimal:
    q = d.quantize(_TWO, rounding=ROUND_HALF_EVEN)
    return Decimal("0.00") if q == 0 else q  # never "-0.00"


def format_percent(ratio: str | Decimal) -> str:
    """A ratio as a percentage: 0.003728 -> '0.37%'."""
    q = _q(Decimal(ratio) * _HUNDRED)
    return _minus(f"{q:f}%")


def format_percentile(ratio: str | Decimal) -> str:
    """A percentile as a whole percentage (half-even): 0.612 -> '61%'. Percentiles are positions, so no decimals."""
    q = (Decimal(ratio) * _HUNDRED).quantize(_ONE, rounding=ROUND_HALF_EVEN)
    return "0%" if q == 0 else _minus(f"{q:f}%")


def direction(value: str | Decimal | None) -> str | None:
    """'ahead' | 'behind' | 'level' from the sign of an excess; None when there is no value."""
    if value is None:
        return None
    d = Decimal(value)
    return "ahead" if d > 0 else "behind" if d < 0 else "level"


def interval_direction(mean: str | Decimal | None, lower: str | Decimal | None, upper: str | Decimal | None) -> str | None:
    """Direction of an aggregate: 'inconclusive' when its interval touches or crosses zero, else the sign of the mean."""
    if mean is None:
        return None
    if lower is not None and upper is not None and Decimal(lower) <= 0 <= Decimal(upper):
        return "inconclusive"
    return direction(mean)


def direction_text(word: str | None) -> str | None:
    """The words shown for a direction; an inconclusive aggregate has no arrow or colour, only this sentence."""
    return "not distinguishable from zero" if word == "inconclusive" else word


_CODE = re.compile(r"^([A-Z][A-Z0-9_]+)(?:: (.*))?$", re.DOTALL)
_TRIPS_DETAIL = re.compile(r"(\d+) trips? available, (\d+) needed")
_CODE_TEXT = {
    # 007 luck test and its candidate exclusions (wording works for a trip or for an alternative)
    "NOT_CLOSED_AT_AS_OF": "This trip had not closed by the chosen date.",
    "CORPORATE_ACTION": "A split, bonus or dividend in this period would distort the prices.",
    "CORPORATE_ACTION_UNKNOWN": "Splits, bonuses and dividends have not been checked for this listing.",
    "CORPORATE_ACTION_COVERAGE_UNDECLARED":
        "Which listings have had splits, bonuses or dividends has not been reviewed, so luck is not computed.",
    "NO_TRIP_SERIES": "No price history is available for the traded stock.",
    "MISSING_BAR": "A price is missing on the opening or closing date.",
    "INSUFFICIENT_HISTORY": "There is not enough price history before the trip opened.",
    "INSUFFICIENT_ALTERNATIVES": "Too few alternatives had usable prices to draw portfolios.",
    "NIFTY_POOL_TOO_SMALL": "Too few Nifty 50 members had usable prices to draw portfolios.",
    "NO_MEMBERSHIP": "Nifty 50 membership is not set up, so this comparison cannot be made.",
    "NO_AVAILABLE_TRIPS": "No trip has a result for this comparison yet.",
    "SAME_AS_TRADED": "This is the stock you traded.",
    "NO_SERIES": "No price history is available for it.",
    "NO_ENTRY_BAR": "It had no price on the day the trip opened.",
    "NOT_IN_UNIVERSE": "It is not in the list of alternatives.",
    "NO_EXIT_BAR": "It had no price on the day the trip closed.",
    # 008 regime split
    "INSUFFICIENT_CALIBRATION": "There is not enough earlier history to judge what is normal volatility for this stock.",
    "DEGENERATE_THRESHOLDS": "The low and high volatility limits came out equal, so no regime can be assigned.",
    "AMBIGUOUS_ISIN": "This trip's trades carry conflicting ISINs, so it is listed but not assigned to a regime.",
}
_PREFIX_TEXT = (
    ("no market-data series", "No price history could be fetched for this listing."),
    ("known corporate action inside the review window", "A split, bonus or dividend in the review window would distort its prices."),
    ("not covered by the corporate-action review register", "Splits, bonuses and dividends have not been reviewed for this listing."),
    ("all traded listings are excluded", "Every listing you traded was left out of this comparison."),
    ("not computed: listing excluded", "No return is shown because this listing was left out of the comparison."),
    ("not computed: not in the luck test", "No return is shown because this trip was not part of the luck test."),
    ("no regime label for this trip", "No volatility regime could be worked out for this trip."),
    ("no reference listing", "No price data yet."),
    ("no bars for", "No price data yet."),
    ("no fee component", "This habit's cost has no separate fee part."),
    ("no known fees", "No fees are known for these trades, or fees do not apply here."),
    ("actual return not available", "The return could not be worked out."),
    ("no exit bar", "No price was available on the trip's closing date."),
    ("insufficient history", "Not enough price history."),
    ("no round trip", "There is no closed trip yet."),
    ("not computed", "This was not computed."),
    ("not available", "This is not available."),
)


def _sentence(text: str) -> str:
    text = text.strip()
    text = text[:1].upper() + text[1:]
    return text if text.endswith((".", "!", "?")) else text + "."


def reason_text(reason: str) -> str:
    """A plain-English sentence for a reason: a code such as NO_MEMBERSHIP, or the analysis' own short text. Never an enum code."""
    if reason.startswith("listing excluded: "):
        return reason_text(reason.removeprefix("listing excluded: "))
    m = _CODE.match(reason)
    if m:
        code, detail = m.group(1), m.group(2) or ""
        counts = _TRIPS_DETAIL.search(detail)
        if code == "INSUFFICIENT_TRIPS":
            return (f"Not enough closed trips for an interval yet: {counts.group(1)} trips · {counts.group(2)} needed."
                    if counts else "Not enough closed trips for an interval yet.")
        if code == "INSUFFICIENT_TRIPS_IN_REGIME":
            return (f"Not enough trips in this regime yet: {counts.group(1)} trips · {counts.group(2)} needed."
                    if counts else "Not enough trips in this regime yet.")
        if code in _CODE_TEXT:
            return _CODE_TEXT[code]
        return _sentence(code.replace("_", " ").lower() + (f": {detail}" if detail else ""))
    low = reason.lower()
    for prefix, text in _PREFIX_TEXT:
        if low.startswith(prefix):
            return text
    return _sentence(reason)


def _group(whole: str) -> str:
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ",".join([*groups, tail])


def format_inr(amount: str | Decimal) -> str:
    """INR with 2 decimals and Indian grouping: 123456.78 -> '₹1,23,456.78'; negatives '\u2212₹1,23,456.78'."""
    q = _q(Decimal(amount))
    whole, frac = f"{abs(q):f}".split(".")
    return f"{MINUS if q < 0 else ''}₹{_group(whole)}.{frac}"


def format_price(amount: str | Decimal) -> str:
    """A per-unit price: 2 dp, but up to 4 dp below one rupee (trailing zeros trimmed to 2 dp). A nonzero price that would round
    to zero at 4 dp is shown as '<₹0.0001', never as a zero price."""
    d = Decimal(amount)
    if abs(d) >= 1:
        return format_inr(d)
    q = d.quantize(_FOUR, rounding=ROUND_HALF_EVEN)
    if q == 0:
        return "<₹0.0001" if d != 0 else "₹0.00"
    text = f"{abs(q):f}"
    while text.endswith("0") and len(text.split(".")[1]) > 2:
        text = text[:-1]
    return f"{MINUS if q < 0 else ''}₹{text}"


def format_metric(value: str, unit: str) -> str:
    """A behaviour-archetype metric for people, by its declared unit. 'count' -> whole number; 'percentage_points' -> a signed
    difference of two proportions ('+12.50 pp'); an unavailable value says so; no declared unit -> the text as given."""
    if value == "unavailable":
        return "Unavailable"
    if unit == "count":
        return format_plain(value)
    if unit == "percentage_points":
        q = _q(Decimal(value) * _HUNDRED)
        return f"+{q:f} pp" if q > 0 else _minus(f"{q:f} pp")
    return value


def pacing_text(market_state: str, next_open: datetime | None) -> str:
    """One sentence on how often prices are looked at again (Feature 017)."""
    if market_state == "OPEN":
        return "The market is open. Prices are checked about once a minute, not every second."
    when = "" if next_open is None else f" ({format_datetime_ist(next_open)})"
    return f"The market is closed. Prices are not refreshed until it opens{when}. Exchange holidays are not modelled."


def freshness_text(flag: str, holdings: int, stale: int, missing: int, sources: list[str], newest: datetime | None,
                   oldest: datetime | None) -> str:
    """One sentence on how current the prices behind a valuation are (Feature 017)."""
    if holdings == 0:
        return "No holdings to value."
    src = " and ".join(sources) if sources else "the data provider"
    if flag == "CURRENT" and newest is not None:
        span = format_datetime_ist(newest) if oldest is None or oldest == newest else             f"between {format_datetime_ist(oldest)} and {format_datetime_ist(newest)}"
        return f"Prices from {src}, as of {span}."
    if flag == "PARTIAL" and newest is not None:
        n = stale + missing
        # PARTIAL means some holdings are priced and some are not, so there are at least two: "holdings" is always plural.
        return (f"{n} of {holdings} holdings {'have' if n != 1 else 'has'} no current price and {'are' if n != 1 else 'is'} not valued. "
                f"The others use prices from {src}, as of {format_datetime_ist(newest)}.")
    if flag == "STALE":
        return "Every available price is older than the allowed age, so none is used."
    return "No price could be fetched, so nothing is valued."


def format_plain(value: str | Decimal) -> str:
    """The exact decimal without exponent or trailing zeros (quantities): '10.000000' -> '10'. No rounding."""
    d = Decimal(value)
    if not d.is_finite():
        raise ValueError("not a finite decimal")
    text = f"{d.normalize():f}" if d != 0 else "0"
    return "0" if text in ("-0", "") else _minus(text)


def format_date(d: date) -> str:
    """'16 Oct 2026' (no zero padding on the day)."""
    return f"{d.day} {_MONTHS[d.month - 1]} {d.year}"


def format_datetime_ist(moment: datetime) -> str:
    """'16 Oct 2026, 10:30 IST' from an aware timestamp."""
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("timestamp must be timezone-aware")
    local = moment.astimezone(IST)
    return f"{format_date(local.date())}, {local:%H:%M} IST"


def date_object(d: date) -> dict:
    return {"iso": d.isoformat(), "display": format_date(d)}


def number(value: str | Decimal | None, kind: str, reason: str | None = None) -> dict:
    """{value, display, unavailable_reason}. `value` is the exact canonical text or None; a None value always carries a reason."""
    if kind not in _KINDS:
        raise ValueError(f"unknown display kind {kind!r}")
    if value is None:
        why = reason or "not available"
        return {"value": None, "display": UNAVAILABLE, "unavailable_reason": why, "reason_text": reason_text(why)}
    d = Decimal(value)
    if not d.is_finite():
        raise ValueError("a displayed number must be finite")
    text = format(d, "f") if isinstance(value, Decimal) else value
    if kind.startswith("inr"):
        shown = format_inr(d)
    elif kind == "price":
        shown = format_price(d)
    elif kind == "percentile":
        shown = format_percentile(d)
    elif kind.startswith("ratio"):
        shown = format_percent(d)
    else:
        shown = format_plain(d)
    return {"value": text, "display": shown + _NOTES.get(kind, ""), "unavailable_reason": None, "reason_text": None}


# ---- Feature 021: checklist wording. Statuses are words, ratios are multiples; all rounding stays here. ----

CHECK_PASS, CHECK_FLAG = "0", "1"  # the numeric form of a status fact: PASS = 0, FLAG = 1 (UNAVAILABLE is the usual Unavailable)
CHECK_LABELS = {
    "earnings_streak": "Profit every year", "debt_to_equity": "Debt to equity", "current_ratio": "Current ratio",
    "interest_coverage": "Interest coverage", "earnings_yield": "Earnings yield against the G-Sec benchmark",
    "cash_conversion": "Profit turned into cash", "owner_earnings": "Owner earnings (profit + depreciation - capex)",
    "return_consistency": "Return on equity and capital held up", "filing_freshness": "Latest annual statement is recent",
    "growth_divergence": "Revenue, receivables and cash flow move together", "promoter_pledge": "Promoter pledge",
    "auditor_qualification": "Auditor remarks", "position_cross_check": "Your buys against the company's statements",
}
CHECK_GROUPS = {"GRAHAM": "Balance-sheet safety (Graham)", "BUFFETT": "Cash and capital quality (Buffett)",
                "GOVERNANCE": "Governance and red flags", "POSITION": "Your position"}


def format_multiple(value: str | Decimal) -> str:
    """'1.5' -> '1.50×' (ratios such as debt to equity); two decimals, half-even. The sign is the multiplication sign, not the letter x:
    the answer guard reads "1.5x" as a scaled number (like 1.5k) and rejects it."""
    return f"{_minus(f'{_q(Decimal(value)):f}')}×"


def check_status_text(value: str) -> str:
    """The word for a status fact value: '0' PASS, '1' FLAG, anything else UNAVAILABLE."""
    return {CHECK_PASS: "PASS", CHECK_FLAG: "FLAG"}.get(value, "UNAVAILABLE")


CHECKLIST_DISCLAIMER_TEXT = ("These are review triggers computed from reported statements: conventions, not a verdict on the business, "
                             "a valuation or a forecast.")
METRIC_LABELS = {  # name -> (label, kind); kinds: count, multiple, ratio, inr, days
    "years_checked": ("Years checked", "count"), "loss_years": ("Years without profit", "count"),
    "debt_to_equity": ("Debt to equity", "multiple"), "current_ratio": ("Current ratio", "multiple"),
    "interest_coverage": ("Operating profit over interest", "multiple"), "earnings_yield": ("Earnings yield", "ratio"),
    "benchmark_yield": ("10-year G-Sec yield", "ratio"), "latest_ratio": ("Cash from operations over profit, latest year", "ratio"),
    "lowest_ratio": ("Cash from operations over profit, weakest year", "ratio"), "owner_earnings": ("Owner earnings", "inr"),
    "lowest_roe": ("Return on equity, weakest year", "ratio"), "lowest_roce": ("Return on capital employed, weakest year", "ratio"),
    "days_since_period_end": ("Days since the period ended", "days"), "revenue_growth": ("Revenue growth", "ratio"),
    "receivables_growth": ("Receivables growth", "ratio"), "averaging_down_buys": ("Buys below your average cost", "count"),
    "into_deterioration": ("Of those, after cash flow fell or debt rose", "count"), "holding_days": ("Days held", "days"),
}


def format_metric_value(name: str, value: str | Decimal | None) -> str:
    """Display text for one checklist metric; a missing value is 'Unavailable', never 0."""
    if value is None:
        return UNAVAILABLE
    kind = METRIC_LABELS.get(name, ("", "count"))[1]
    if kind == "multiple":
        return format_multiple(value)
    if kind == "ratio":
        return format_percent(value)
    if kind == "inr":
        return format_inr(value)
    if kind == "days":
        return format_plain(value) + " days"
    return format_plain(value)
