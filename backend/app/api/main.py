import asyncio
import contextlib
from collections.abc import Callable
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
import secrets
from uuid import UUID, uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.pack_store import PackStore
from app.api.routes import fundamentals as fundamentals_routes
from app.api.routes import ai_settings, analysis, analyst, audit, auth, brokers, copilot, health, imports, overview, portfolio, sources, trades
from app.api.otp_wiring import build_sender
from app.api.routes.auth import auth_error
from app.api.routes.brokers import broker_error
from app.domain.secret import Secret
from app.providers.broker.http import BrokerHttp
from app.providers.broker.port import Credentials
from app.providers.broker.registry import default_connectors
from app.api.deps import build_broker_service
from app.domain.pacing import OPEN_REFRESH_SECONDS
from app.services.broker_autosync import BrokerAutoSync
from app.services.broker_sessions import BrokerSessions
from app.services.auth import AuthError
from app.services.broker_sync import BrokerSyncError
from app.analyst.llm_openai import list_ollama_models
from app.analyst.runtime_settings import RuntimeAISettings
from app.config import Settings
from app.db.session import make_session_factory
from app.providers.market.port import MarketDataProvider
from app.providers.market.yahoo import YahooProvider
from app.providers.cas.casparser_adapter import CasparserAdapter
from app.services.benchmarks_config import BenchmarkConfig, load_benchmarks
from app.services.fundamentals_store import FundamentalsStore
from app.services.analysis_config_builder import ConfigProvider, load_reference
from app.services.analysis_toml import load_ledger_actions
from app.services.charges_config import load_charges_config
from app.services.portfolio_analysis import AnalysisConfig
from app.services.analysis_read import AnalysisCache
from app.services.errors import AnalysisTripNotFoundError, BatchNotFoundError, LedgerBusyError, LedgerError, SourceNotFoundError, TradeNotFoundError
from app.services.users import ensure_user


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _broker_apps(settings: Settings) -> dict[str, Credentials]:
    apps: dict[str, Credentials] = {}
    if settings.zerodha_api_key and settings.zerodha_api_secret:
        apps["zerodha"] = Credentials(settings.zerodha_api_key.strip(), Secret(settings.zerodha_api_secret.get_secret_value()))
    return apps


async def _ledger_error(_: Request, exc: LedgerError) -> JSONResponse:
    if isinstance(exc, (TradeNotFoundError, AnalysisTripNotFoundError, SourceNotFoundError, BatchNotFoundError)):
        status = 404
    elif isinstance(exc, LedgerBusyError):
        status = 409
    else:
        status = 422
    return JSONResponse(
        status_code=status, content={"detail": {"code": exc.code, "message": str(exc)}}
    )


async def _autosync_loop(app: FastAPI) -> None:
    """Feature 033: once a minute, sync every authorised broker while the market is open (the job itself checks the market)."""
    job = BrokerAutoSync(app.state.broker_sessions, app.state.session_factory, lambda s: build_broker_service(app.state, s), app.state.clock)
    while True:
        await asyncio.sleep(OPEN_REFRESH_SECONDS)
        await asyncio.to_thread(job.run_once)


def create_app(
    *,
    session_factory: Callable | None = None,
    settings: Settings | None = None,
    clock: Callable[[], datetime] = _utc_now,
    id_factory: Callable[[], UUID] = uuid4,
    market_data: MarketDataProvider | None = None,
    history_provider=None,
    analysis_config: AnalysisConfig | None = None,
    retriever=None,
    analyst_llm=None,
    corporate_actions: tuple | None = None,
    charges_config=None,
    analysis_config_provider=None,
    cas_parser=None,
    fundamentals=None,
    sector_map=None,
    benchmark=None,
    broker_connectors=None,
    broker_apps=None,
    otp_sender=None,
) -> FastAPI:
    """Application factory; run with `uvicorn app.api.main:create_app --factory`."""
    settings = settings or Settings()
    if session_factory is None:
        if not settings.database_url:
            raise RuntimeError("ALTERFOLIO_DATABASE_URL is required to run the server")
        if not settings.database_url.startswith("postgresql"):
            raise RuntimeError("only PostgreSQL is supported when running the server (SQLite is test-only)")
        session_factory = make_session_factory(settings.database_url)
        seed_user = True
        if corporate_actions is None:  # a real server run reads the owner-reviewed file; injected sessions (tests) get none
            corporate_actions = load_ledger_actions(Path(settings.ledger_corporate_actions_path))
        if charges_config is None:
            charges_config = load_charges_config(Path(settings.statutory_charges_path))
        if analysis_config is None and analysis_config_provider is None:  # a real run builds the config from the files
            bundle = load_reference(Path(settings.config_dir), Path(settings.reference_dir))
            analysis_config_provider = ConfigProvider(bundle)
            sector_map = sector_map if sector_map is not None else bundle.sector_map
        if benchmark is None:
            benchmark = load_benchmarks(Path(settings.benchmarks_path))
    else:
        seed_user = False

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if seed_user:
            with session_factory() as session:
                ensure_user(session, settings.user_id)
                session.commit()
        task = asyncio.create_task(_autosync_loop(app)) if settings.broker_autosync else None
        yield
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    app = FastAPI(title="Alterfolio V2", lifespan=lifespan)
    app.state.session_factory = session_factory
    app.state.settings = settings
    app.state.clock = clock
    app.state.id_factory = id_factory
    app.state.market_data = market_data or YahooProvider(timeout_seconds=settings.market_timeout_seconds)
    app.state.history_provider = history_provider or YahooProvider(timeout_seconds=settings.market_timeout_seconds)
    app.state.analysis_config = analysis_config or AnalysisConfig()
    app.state.fundamentals = fundamentals if fundamentals is not None else FundamentalsStore(Path(settings.fundamentals_dir))  # missing files = none ingested
    app.state.sector_map = sector_map  # industry per ISIN (to recognise banks); None without reference files
    app.state.benchmark = benchmark or BenchmarkConfig(None, "", None)  # empty = no verified G-Sec yield configured
    app.state.cas_parser = cas_parser or CasparserAdapter()  # the only place the concrete CAS adapter is chosen (library loads on use)
    app.state.analysis_config_provider = analysis_config_provider  # per-user config from files; None: the static config above
    app.state.corporate_actions = tuple(corporate_actions or ())
    app.state.charges_config = charges_config  # None: no rates, so the charges view answers UNAVAILABLE
    app.state.analysis_cache = AnalysisCache()  # in process, no TTL; keyed by the ledger version (Feature 013a)
    app.state.retriever = retriever  # None: no document retrieval wired (the analyst then cites no passages)
    app.state.runtime_ai = RuntimeAISettings()  # the in-app model picker: process memory only, keys never persisted (Feature 019)
    app.state.packs = PackStore()  # prompt-pack snapshots: process memory, per user, expire (Feature 019)
    app.state.ollama_probe = lambda url: list_ollama_models(url)
    app.state.analyst_llm = analyst_llm  # None: AI_PROVIDER decides (default none, offline)
    app.state.broker_connectors = broker_connectors if broker_connectors is not None else default_connectors(BrokerHttp())  # the one place concrete brokers are chosen (Feature 033)
    app.state.broker_apps = broker_apps if broker_apps is not None else _broker_apps(settings)  # the app's own key and secret per broker, from settings
    app.state.broker_sessions = BrokerSessions()  # logins: process memory only, never persisted
    app.state.otp_sender = otp_sender if otp_sender is not None else build_sender(settings)  # the one place a code sender is chosen (Feature 034)
    app.state.auth_secret = settings.auth_secret.get_secret_value() if settings.auth_secret else secrets.token_hex(32)  # unset: per process
    app.add_exception_handler(LedgerError, _ledger_error)
    app.add_exception_handler(AuthError, auth_error)
    app.add_exception_handler(BrokerSyncError, broker_error)
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(trades.router)
    app.include_router(imports.router)
    app.include_router(brokers.router)
    app.include_router(portfolio.router)
    app.include_router(sources.router)
    app.include_router(overview.router)
    app.include_router(audit.router)
    app.include_router(copilot.router)
    app.include_router(fundamentals_routes.router)
    app.include_router(ai_settings.router)
    app.include_router(analyst.router)
    app.include_router(analysis.router)
    return app
