"""Feature 020: wording for the CAS snapshot. Values are as printed on the statement; nothing is re-priced or estimated."""

from app.domain.display import format_date, format_datetime_ist, format_inr, format_plain, format_price
from app.schemas.cas import CasHoldingOut, CasSnapshotOut
from app.services.cas_import import CasSnapshotView

TOTAL_NOTE = ("As entered / CAS snapshot: values are as printed on the statement and are not included in your total assets. "
              "Holdings your ledger already holds are listed but left out of this total, so nothing is counted twice.")


def present_snapshot(v: CasSnapshotView) -> CasSnapshotOut:
    if v.period_from and v.period_to:
        period = f"{format_date(v.period_from)} to {format_date(v.period_to)}"
    else:
        period = "Period not stated on the statement"
    holdings = [CasHoldingOut(
        isin=h.isin, name=h.name, kind=h.kind, quantity=h.quantity, quantity_display=format_plain(h.quantity), price=h.price,
        price_display="Not stated" if h.price is None else format_price(h.price), value=h.value, value_display=format_inr(h.value),
        in_ledger=h.in_ledger, overlap_text="Also in your ledger: counted there, not here." if h.in_ledger else "Only on this statement.")
        for h in v.holdings]
    return CasSnapshotOut(
        id=str(v.id), source_label=v.source_label, period_display=period, pan_masked=v.pan_masked, recorded_at=v.recorded_at,
        freshness_text=f"As entered / CAS snapshot, imported {format_datetime_ist(v.recorded_at)}.", warning_count=v.warning_count,
        holdings=holdings, not_in_ledger_value=v.not_in_ledger_value, not_in_ledger_display=format_inr(v.not_in_ledger_value),
        overlap_count=v.overlap_count, total_note=TOTAL_NOTE)
