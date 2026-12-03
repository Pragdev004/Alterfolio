from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends

from app.api.card_presenter import present_card
from app.api.charges_presenter import present_charges
from app.api.deps import get_analysis_reader, get_charges_config, get_current_user_id, get_import_service, get_ledger
from app.schemas.audit import CardOut
from app.services.analysis_read import AnalysisReadService
from app.services.charges import estimate_charges
from app.services.import_coverage import find_gaps, gap_warning
from app.services.ledger import LedgerService
from app.services.tradebook_import import TradebookImportService

router = APIRouter(prefix="/audit")


@router.get("/card", response_model=CardOut)
def card(
    as_of: date | None = None,
    user_id: UUID = Depends(get_current_user_id),
    reader: AnalysisReadService = Depends(get_analysis_reader),
    ledger: LedgerService = Depends(get_ledger),
    importer: TradebookImportService = Depends(get_import_service),
    config=Depends(get_charges_config),
):
    """Server-built facts for the shareable audit card. Point-in-time: analysis and gaps use only dates up to the as-of day."""
    day, _ = reader.resolve_as_of(as_of)
    view = reader.view(user_id, day)
    report = estimate_charges(ledger.entries(user_id=user_id), config, corporate_actions=ledger.corporate_actions)
    status = importer.status(user_id=user_id)
    n = status.rejected_rows_total
    warning = None if n == 0 else f"{n} {'row was' if n == 1 else 'rows were'} rejected at import; figures may be wrong"
    return present_card(view, report, warning, gap_warning(find_gaps(list(status.coverage), day)), present_charges(report).confidence_text)
