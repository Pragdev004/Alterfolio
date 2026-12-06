from collections.abc import Iterator
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from datetime import timedelta

from app.providers.market.port import MarketDataProvider
from app.services.analysis_read import AnalysisReadService
from app.services.auth import AuthError, AuthService
from app.api.price_wiring import close_on_or_before
from app.repositories.trade_repository import TradeRepository
from app.services.broker_sync import BrokerSyncService
from app.services.cas_import import CasImportService
from app.services.fundamental_audit_service import FundamentalAuditService
from app.services.ledger import LedgerService
from app.services.portfolio_analysis import PortfolioAnalysisService
from app.services.portfolio_summary import PortfolioSummaryService
from app.services.sources import SourceService
from app.services.tradebook_import import TradebookImportService


def get_session(request: Request) -> Iterator[Session]:
    session = request.app.state.session_factory()
    try:
        yield session
    finally:
        session.close()  # rolls back anything a route did not commit


SESSION_COOKIE = "alterfolio_session"


def _auth_service(request: Request, session: Session) -> AuthService:
    st = request.app.state
    return AuthService.for_session(session, sender=st.otp_sender, secret=st.auth_secret, clock=st.clock, id_factory=st.id_factory,
                                   local_user_id=st.settings.user_id)


def get_auth_service(request: Request, session: Session = Depends(get_session)) -> AuthService:
    return _auth_service(request, session)


def get_current_user_id(request: Request, session: Session = Depends(get_session)) -> UUID:
    """The signed-in user (Feature 034), else the single local user (U7). `auth_required` closes the second door."""
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        user_id = _auth_service(request, session).user_for_token(token)  # touches the database only when a cookie arrives
        if user_id is not None:
            return user_id
    if request.app.state.settings.auth_required:
        raise AuthError("not_signed_in", "Sign in to continue.")
    return request.app.state.settings.user_id


def get_ledger(request: Request, session: Session = Depends(get_session)) -> LedgerService:
    return LedgerService.for_session(
        session, clock=request.app.state.clock, id_factory=request.app.state.id_factory,
        corporate_actions=request.app.state.corporate_actions,
    )


def get_import_service(request: Request, session: Session = Depends(get_session)) -> TradebookImportService:
    return TradebookImportService.for_session(
        session, clock=request.app.state.clock, id_factory=request.app.state.id_factory,
        corporate_actions=request.app.state.corporate_actions,
    )


def build_broker_service(st, session: Session) -> BrokerSyncService:
    """One way to build the service, shared by the routes and the background sync job."""
    importer = TradebookImportService.for_session(session, clock=st.clock, id_factory=st.id_factory, corporate_actions=st.corporate_actions)
    return BrokerSyncService(st.broker_connectors, st.broker_apps, st.broker_sessions, importer, TradeRepository(session), clock=st.clock)


def get_broker_service(request: Request, session: Session = Depends(get_session)) -> BrokerSyncService:
    return build_broker_service(request.app.state, session)


def get_source_service(request: Request, session: Session = Depends(get_session)) -> SourceService:
    return SourceService.for_session(session, clock=request.app.state.clock, id_factory=request.app.state.id_factory)


def get_cas_service(request: Request, session: Session = Depends(get_session)) -> CasImportService:
    return CasImportService.for_session(session, request.app.state.cas_parser, clock=request.app.state.clock,
                                        id_factory=request.app.state.id_factory)


def get_fundamental_audit(request: Request, ledger: LedgerService = Depends(get_ledger)) -> FundamentalAuditService:
    st = request.app.state
    return FundamentalAuditService(ledger, st.fundamentals, sector_map=st.sector_map, benchmark=st.benchmark,
                                   price_for=close_on_or_before(st.history_provider, st.clock))


def get_charges_config(request: Request):
    return request.app.state.charges_config


def get_market_data(request: Request) -> MarketDataProvider:
    return request.app.state.market_data


def get_summary_service(
    request: Request,
    ledger: LedgerService = Depends(get_ledger),
    market_data: MarketDataProvider = Depends(get_market_data),
) -> PortfolioSummaryService:
    return PortfolioSummaryService(
        ledger,
        market_data,
        clock=request.app.state.clock,
        stale_after=timedelta(days=request.app.state.settings.quote_stale_after_days),
    )


def _analysis_config(request: Request, session: Session, user_id: UUID):
    """The injected config (tests), else the per-user config built from the reference files (a real run, Feature 020)."""
    provider = request.app.state.analysis_config_provider
    if provider is None:
        return request.app.state.analysis_config
    return provider(session, user_id, request.app.state.clock())


def get_analysis_service(request: Request, session: Session = Depends(get_session), user_id: UUID = Depends(get_current_user_id)) -> PortfolioAnalysisService:
    return PortfolioAnalysisService.for_session(
        session, provider=request.app.state.history_provider, clock=request.app.state.clock,
        config=_analysis_config(request, session, user_id),
    )


def get_analysis_reader(request: Request, session: Session = Depends(get_session), user_id: UUID = Depends(get_current_user_id)) -> AnalysisReadService:
    return AnalysisReadService.for_session(
        session, provider=request.app.state.history_provider, clock=request.app.state.clock,
        config=_analysis_config(request, session, user_id), cache=request.app.state.analysis_cache,
    )
