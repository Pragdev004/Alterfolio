from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends

from app.api.deps import get_charges_config, get_current_user_id, get_import_service, get_ledger
from app.domain.display import format_date, format_inr, format_plain, format_price
from app.schemas.copilot import BreakdownIn, BreakdownOut, CellOut, TotalOut
from app.schemas.trade import money_str
from app.services.breakdown import Breakdown, Cell, build_breakdown
from app.services.errors import BatchNotFoundError
from app.services.ledger import LedgerService
from app.services.tradebook_import import TradebookImportService

router = APIRouter(prefix="/api/copilot")

_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _cell(c: Cell) -> CellOut:
    """Server formatting of one cell; an unavailable value says so. The frontend shows `display` and formats nothing."""
    if c.value is None:
        return CellOut(value=None, display="Unavailable")
    if c.kind == "date":
        return CellOut(value=c.value.isoformat(), display=format_date(c.value))
    if c.kind == "month":
        return CellOut(value=c.value.isoformat(), display=f"{_MONTHS[c.value.month - 1]} {c.value.year}")
    if c.kind == "count":
        return CellOut(value=str(int(c.value)), display=format_plain(c.value))
    if c.kind in ("qty", "price", "inr"):  # quantized once, here, like every other API amount (6 decimals)
        shown = {"qty": format_plain, "price": format_price, "inr": format_inr}[c.kind](c.value)
        return CellOut(value=money_str(c.value), display=shown)
    return CellOut(value=str(c.value), display=str(c.value))


def present_breakdown(b: Breakdown) -> BreakdownOut:
    return BreakdownOut(kind=b.kind, title=b.title, columns=list(b.columns), rows=[[_cell(c) for c in row] for row in b.rows],
                        totals=[TotalOut(label=label, **_cell(c).model_dump()) for label, c in b.totals], notes=list(b.notes))


@router.post("/breakdown", response_model=BreakdownOut)
def breakdown(
    body: BreakdownIn,
    user_id: UUID = Depends(get_current_user_id),
    ledger: LedgerService = Depends(get_ledger),
    importer: TradebookImportService = Depends(get_import_service),
    config=Depends(get_charges_config),
):
    """Exact Decimal breakdowns from typed parameters. No model is involved; user-scoped; `as_of` cuts by trade time."""
    note = None
    if body.kind == "batch" and body.batch_id is not None:  # a missing id is the service's 422, not a 404
        found = next((s.batch for s in importer.status(user_id=user_id).batches if s.batch.id == body.batch_id), None)
        if found is None:
            raise BatchNotFoundError()
        span = "" if found.covered_from is None else f"; it covers {format_date(found.covered_from)} to {format_date(found.covered_to)}"
        note = (f"Upload {found.file_name}: {found.imported} rows imported, {found.duplicates} already imported, "
                f"{found.rejected_total} rejected{span}.")
    result = build_breakdown(ledger.entries(user_id=user_id), body.kind, config=config, corporate_actions=ledger.corporate_actions,
                             isin=body.isin, start=body.from_date, end=body.to_date, batch_id=body.batch_id, as_of=body.as_of,
                             batch_note=note)
    return present_breakdown(result)
