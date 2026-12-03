from collections.abc import Iterator
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from datetime import timedelta

from app.providers.market.port import MarketDataProvider
from app.services.analysis_read import AnalysisReadService
from app.api.price_wiring import close_on_or_before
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


def get_current_user_id(request: Request) -> UUID:
    """Single local user (U7). Replace this one dependency when real auth arrives."""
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
