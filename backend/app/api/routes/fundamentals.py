from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from app.api.checklist_presenter import present
from app.api.deps import get_current_user_id, get_fundamental_audit
from app.domain.timezones import IST
from app.schemas.fundamentals import ChecklistAuditOut
from app.services.fundamental_audit_service import FundamentalAuditService

router = APIRouter(prefix="/api/fundamentals")


@router.get("/audit", response_model=ChecklistAuditOut)
def fundamentals_audit(request: Request, as_of: date | None = None, user_id: UUID = Depends(get_current_user_id),
                       service: FundamentalAuditService = Depends(get_fundamental_audit)):
    """The Business and cash quality checklist for each position held on `as_of` (default: today, IST). Point-in-time: only statements
    public on that day are used. User-scoped. Review triggers about reported statements, never a valuation or advice."""
    day = as_of or request.app.state.clock().astimezone(IST).date()
    return present(service.audit_holdings(user_id=user_id, as_of=day), day, request.app.state.benchmark)
