from collections.abc import Iterator
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from datetime import timedelta

from app.providers.market.port import MarketDataProvider
from app.services.analysis_read import AnalysisReadService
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


def get_analysis_service(request: Request, session: Session = Depends(get_session)) -> PortfolioAnalysisService:
    return PortfolioAnalysisService.for_session(
        session, provider=request.app.state.history_provider, clock=request.app.state.clock,
        config=request.app.state.analysis_config,
    )


def get_analysis_reader(request: Request, session: Session = Depends(get_session)) -> AnalysisReadService:
    return AnalysisReadService.for_session(
        session, provider=request.app.state.history_provider, clock=request.app.state.clock,
        config=request.app.state.analysis_config, cache=request.app.state.analysis_cache,
    )
