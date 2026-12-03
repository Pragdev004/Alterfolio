"""Feature 016: which dates do the uploaded tradebooks cover, and where are the gaps? Pure, stdlib + domain only.

A batch records the first and last trade date (IST) of its valid rows. Coverage is the union of those ranges; ranges that
overlap or touch (next day) merge. A gap is the span between two merged ranges. Before the first range is not a gap (nothing
is known to be missing there). Limit, stated in the wording: a file reveals only its first and last trade, not the period
the broker was asked for, so a quiet stretch with no trades looks like a gap. It is a warning, not an error.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from app.domain.display import format_date

_ONE = timedelta(days=1)


@dataclass(frozen=True)
class DateRange:
    start: date
    end: date

    def __post_init__(self) -> None:
        if self.end < self.start:
            raise ValueError("a range ends before it starts")


def merge_ranges(ranges: list[DateRange]) -> list[DateRange]:
    """Union of ranges, sorted; overlapping or touching (next day) ranges merge."""
    merged: list[DateRange] = []
    for r in sorted(ranges, key=lambda x: (x.start, x.end)):
        if merged and r.start <= merged[-1].end + _ONE:
            if r.end > merged[-1].end:
                merged[-1] = DateRange(merged[-1].start, r.end)
        else:
            merged.append(r)
    return merged


def find_gaps(merged: list[DateRange], as_of: date | None = None) -> list[DateRange]:
    """Spans strictly between consecutive merged ranges. With `as_of`, dates after it are ignored (no hindsight): a gap that
    starts after `as_of` is dropped and one that ends after it is cut at `as_of`."""
    gaps = []
    for before, after in zip(merged, merged[1:]):
        start, end = before.end + _ONE, after.start - _ONE
        if as_of is not None:
            if start > as_of:
                continue
            end = min(end, as_of)
        gaps.append(DateRange(start, end))
    return gaps


def gap_text(gap: DateRange) -> str:
    return f"No uploaded tradebook has trades dated between {format_date(gap.start)} and {format_date(gap.end)}."


GAP_WARNING_SUFFIX = " Figures that depend on those dates may be incomplete."


def gap_warning(gaps: list[DateRange]) -> str | None:
    """One sentence for the Holdings and Trips banners; None when there is no gap."""
    if not gaps:
        return None
    if len(gaps) == 1:
        return gap_text(gaps[0]) + GAP_WARNING_SUFFIX
    return f"{len(gaps)} date ranges are not covered by any uploaded tradebook." + GAP_WARNING_SUFFIX
