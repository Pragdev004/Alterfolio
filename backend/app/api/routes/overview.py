from uuid import UUID

from fastapi import APIRouter, Depends

from app.api.charges_presenter import present_charges
from app.api.deps import get_charges_config, get_current_user_id, get_import_service, get_ledger, get_source_service, get_summary_service
from app.api.routes.portfolio import _freshness, _pacing
from app.api.routes.sources import _last_import
from app.schemas.overview import OverviewOut
from app.services.charges import estimate_charges
from app.services.ledger import LedgerService
from app.services.overview import build_overview
from app.services.portfolio_summary import PortfolioSummaryService
from app.services.sources import SourceService
from app.services.tradebook_import import TradebookImportService

router = APIRouter(prefix="/overview")

_NOTES = [
    "Assets are your holdings at the latest price plus any balances you typed under Sources, shown as you entered them.",
    "Liabilities and bank balances exist only if you enter them; nothing is assumed.",
    "Cashflow is trading cashflow from your tradebooks (sell value in, buy value out). Transfers between accounts are not modelled.",
    "A stock listed on NSE and BSE counts once (holdings are keyed by ISIN). No demat or CAS import exists yet, so broker and demat views cannot overlap.",
]


@router.get("", response_model=OverviewOut)
def overview(
    user_id: UUID = Depends(get_current_user_id),
    summary_service: PortfolioSummaryService = Depends(get_summary_service),
    ledger: LedgerService = Depends(get_ledger),
    sources: SourceService = Depends(get_source_service),
    importer: TradebookImportService = Depends(get_import_service),
    config=Depends(get_charges_config),
):
    s = summary_service.summary(user_id=user_id)
    entries = ledger.entries(user_id=user_id)
    report = estimate_charges(entries, config, corporate_actions=ledger.corporate_actions)
    states = sources.states(user_id=user_id, last_import_at=_last_import(importer, user_id))
    d = build_overview(s, report, states, entries)
    fresh, pace = _freshness(s), _pacing(s.valuation_time)
    out = OverviewOut(
        status=d.status, holdings_count=d.holdings_count, valued_holdings_count=d.valued_count, total_assets=d.total_assets,
        holdings_value=d.holdings_value, typed_assets=d.typed_assets, liabilities=d.liabilities, net_worth=d.net_worth,
        realized_gross=d.realized_gross, realized_net=d.realized_net, unrealized=d.unrealized, credits=d.credits, debits=d.debits,
        net_cashflow=d.net_cashflow, stale_sources=d.stale_sources, freshness_text=fresh.text, pacing_text=pace.text, refresh_after_seconds=pace.refresh_after_seconds,
        charges_confidence_text=present_charges(report).confidence_text, notes=_NOTES)
    out._reasons = d.reasons
    return out
