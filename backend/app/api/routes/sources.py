from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from pydantic import SecretStr

from app.api.cas_presenter import present_snapshot
from app.api.deps import get_cas_service, get_current_user_id, get_import_service, get_ledger, get_session, get_source_service
from app.api.sources_presenter import present_profiles, present_source
from app.domain.display import format_date
from app.schemas.cas import CasLatestOut
from app.schemas.sources import BalanceIn, BalanceOut, ProfileIn, SourceProfileOut, SourceIn, SourceOut
from app.services.cas_import import MAX_CAS_BYTES, CasImportService
from app.services.errors import CasImportError
from app.services.ledger import LedgerService
from app.services.sources import SourceService
from app.services.tradebook_import import TradebookImportService

router = APIRouter(prefix="/sources")


def _last_import(importer: TradebookImportService, user_id: UUID):
    batches = importer.status(user_id=user_id).batches
    return batches[0].batch.created_at if batches else None  # newest first


@router.get("", response_model=list[SourceProfileOut])
def list_sources(
    as_of: date | None = None,
    user_id: UUID = Depends(get_current_user_id),
    service: SourceService = Depends(get_source_service),
    importer: TradebookImportService = Depends(get_import_service),
):
    """Profiles with their sources. Balances dated after `as_of` are ignored (no hindsight)."""
    states = service.states(user_id=user_id, as_of=as_of, last_import_at=_last_import(importer, user_id))
    return present_profiles(service.profiles(user_id=user_id), states)


@router.post("/profiles", status_code=201, response_model=SourceProfileOut)
def create_profile(body: ProfileIn, user_id: UUID = Depends(get_current_user_id), service: SourceService = Depends(get_source_service),
                   session=Depends(get_session)):
    raw = None if body.pan is None else body.pan.get_secret_value()
    profile = service.create_profile(user_id=user_id, label=body.label, pan=raw)
    session.commit()
    return SourceProfileOut(id=profile.id, label=profile.label, pan_masked=profile.pan_masked, sources=[])


@router.post("", status_code=201, response_model=SourceOut)
def create_source(body: SourceIn, user_id: UUID = Depends(get_current_user_id), service: SourceService = Depends(get_source_service),
                  importer: TradebookImportService = Depends(get_import_service), session=Depends(get_session)):
    src = service.create_source(user_id=user_id, profile_id=body.profile_id, kind=body.kind, name=body.name, broker_code=body.broker_code)
    session.commit()
    state = next(s for s in service.states(user_id=user_id, last_import_at=_last_import(importer, user_id)) if s.source.id == src.id)
    return present_source(state)


@router.post("/{source_id}/balances", status_code=201, response_model=BalanceOut)
def add_balance(source_id: UUID, body: BalanceIn, user_id: UUID = Depends(get_current_user_id),
                service: SourceService = Depends(get_source_service), session=Depends(get_session)):
    row = service.add_balance(user_id=user_id, source_id=source_id, as_of=body.as_of, amount=body.amount)
    session.commit()
    return BalanceOut(id=row.id, as_of=row.as_of, as_of_display=format_date(row.as_of), amount=row.amount, recorded_at=row.recorded_at)


@router.get("/{source_id}/balances", response_model=list[BalanceOut])
def balances(source_id: UUID, user_id: UUID = Depends(get_current_user_id), service: SourceService = Depends(get_source_service)):
    return [BalanceOut(id=b.id, as_of=b.as_of, as_of_display=format_date(b.as_of), amount=b.amount, recorded_at=b.recorded_at)
            for b in service.balances(user_id=user_id, source_id=source_id)]


# ---- CAS statement import (Feature 020) ------------------------------------------------------------------------------------

def _ledger_isins(ledger: LedgerService, user_id: UUID) -> frozenset[str]:
    return frozenset(h.key.isin for h in ledger.holdings(user_id=user_id) if getattr(h.key, "isin", None))


@router.post("/cas", status_code=201, response_model=CasLatestOut)
def import_cas(
    request: Request,
    file: UploadFile = File(...),
    password: SecretStr = Form(...),
    user_id: UUID = Depends(get_current_user_id),
    service: CasImportService = Depends(get_cas_service),
    ledger: LedgerService = Depends(get_ledger),
    session=Depends(get_session),
):
    """Import a CAS PDF. The password unlocks it once and is dropped: never stored, logged or echoed. Only the masked PAN is kept."""
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > MAX_CAS_BYTES + 64 * 1024:
        raise CasImportError("invalid_cas_file", f"the statement must be a PDF of at most {MAX_CAS_BYTES // (1024 * 1024)} MiB")
    content = file.file.read(MAX_CAS_BYTES + 1)
    service.import_statement(user_id=user_id, content=content, password=password.get_secret_value())
    session.commit()
    latest = service.latest(user_id=user_id, ledger_isins=_ledger_isins(ledger, user_id))
    return CasLatestOut(snapshot=present_snapshot(latest) if latest else None, empty_text="")


@router.get("/cas", response_model=CasLatestOut)
def latest_cas(user_id: UUID = Depends(get_current_user_id), service: CasImportService = Depends(get_cas_service),
               ledger: LedgerService = Depends(get_ledger)):
    """The newest imported statement, each holding flagged when the ledger already holds that ISIN."""
    latest = service.latest(user_id=user_id, ledger_isins=_ledger_isins(ledger, user_id))
    return CasLatestOut(snapshot=present_snapshot(latest) if latest else None,
                        empty_text="No CAS statement imported yet. Upload one from CAMS, KFintech, NSDL or CDSL.")
