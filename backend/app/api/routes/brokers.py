"""Feature 033: connect a broker and sync its trades. Transport only: the service owns every rule and the connector owns every broker detail."""

from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import SecretStr

from app.api.brokers_presenter import present_broker, present_sync
from app.api.deps import get_broker_service, get_current_user_id
from app.domain.secret import Secret
from app.schemas.brokers import AuthoriseOut, BrokerOut, SyncOut, TokenIn
from app.services.broker_sync import BrokerSyncError, BrokerSyncService

router = APIRouter(prefix="/brokers")

_STATUS = {"unknown_broker": 404, "not_connected": 409, "not_started": 409, "state_mismatch": 400, "not_a_token_broker": 422,
           "token_expired": 409, "not_configured": 409}  # anything else a broker said is a bad gateway


async def broker_error(_: Request, exc: BrokerSyncError) -> JSONResponse:
    return JSONResponse(status_code=_STATUS.get(exc.code, 502), content={"detail": {"code": exc.code, "message": str(exc)}})


def _redirect_uri(request: Request, code: str) -> str:
    return f"{request.app.state.settings.public_base_url.rstrip('/')}/brokers/{code}/callback"


def _one(service: BrokerSyncService, user_id: UUID, code: str, request: Request) -> BrokerOut:
    status = next((s for s in service.status(user_id=user_id) if s.info.code == code), None)
    if status is None:
        raise BrokerSyncError("unknown_broker", "This broker is not supported.")
    return present_broker(status, _redirect_uri(request, code))


@router.get("", response_model=list[BrokerOut])
def list_brokers(request: Request, user_id: UUID = Depends(get_current_user_id), service: BrokerSyncService = Depends(get_broker_service)):
    """The supported brokers, each with what it can and cannot fetch, and whether it is authorised now."""
    return [present_broker(s, _redirect_uri(request, s.info.code)) for s in service.status(user_id=user_id)]


@router.post("/{code}/connect", response_model=AuthoriseOut)
def connect(code: str, request: Request, user_id: UUID = Depends(get_current_user_id),
            service: BrokerSyncService = Depends(get_broker_service)):
    """Step 2: start the broker's login with Alterfolio's own registered app. The user types no key and no secret."""
    step = service.connect(user_id=user_id, code=code, redirect_uri=_redirect_uri(request, code))
    return AuthoriseOut(kind=step.kind, url=step.url)


@router.get("/{code}/callback")
def callback(code: str, request: Request, user_id: UUID = Depends(get_current_user_id),
             service: BrokerSyncService = Depends(get_broker_service)):
    """Step 3, where the broker sends the browser back. Only a stable code reaches the page, never a token or a message."""
    base = request.app.state.settings.frontend_url.rstrip("/")
    try:
        service.complete(user_id=user_id, code=code, params=dict(request.query_params))
        result = "connected"
    except BrokerSyncError as e:
        result = e.code
    return RedirectResponse(f"{base}/sources?{urlencode({'broker': code, 'result': result})}", status_code=303)


@router.post("/{code}/token", response_model=BrokerOut)
def paste_token(code: str, body: TokenIn, request: Request, user_id: UUID = Depends(get_current_user_id),
                service: BrokerSyncService = Depends(get_broker_service)):
    """Step 3 for brokers whose login is a token the user makes in the broker's own settings."""
    service.paste_token(user_id=user_id, code=code, token=_secret(body.access_token))
    return _one(service, user_id, code, request)


@router.post("/{code}/sync", response_model=SyncOut)
def sync(code: str, user_id: UUID = Depends(get_current_user_id), service: BrokerSyncService = Depends(get_broker_service)):
    """Fetch trades and store them as one import batch. Safe to repeat: the ledger dedupes by the broker's trade id."""
    return present_sync(service.sync(user_id=user_id, code=code))


@router.delete("/{code}", status_code=204)
def disconnect(code: str, user_id: UUID = Depends(get_current_user_id), service: BrokerSyncService = Depends(get_broker_service)):
    service.disconnect(user_id=user_id, code=code)
    return Response(status_code=204)


def _secret(value: SecretStr) -> Secret:
    return Secret(value.get_secret_value())
