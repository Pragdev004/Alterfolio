from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends

from app.api.charges_presenter import present_charges
from app.api.deps import get_charges_config, get_current_user_id, get_ledger, get_summary_service
from app.schemas.charges import ChargesOut
from app.services.charges import estimate_charges
from app.domain.display import freshness_text, pacing_text
from app.domain.pacing import pace
from app.schemas.summary import FreshnessOut, PacingOut, QuoteOut, SummaryHoldingOut, SummaryOut
from app.schemas.trade import HoldingOut, ListingOut
from app.services.errors import HistoricalValuationUnsupportedError, InvalidTradeError
from app.services.ledger import LedgerService
from app.services.portfolio_summary import PortfolioSummaryService, QuoteStatus, ValuedHolding, freshness_of

router = APIRouter(prefix="/portfolio")


@router.get("/holdings", response_model=list[HoldingOut])
def holdings(
    as_of: datetime | None = None,
    user_id: UUID = Depends(get_current_user_id),
    ledger: LedgerService = Depends(get_ledger),
):
    return [
        HoldingOut(
            isin=h.key.isin,
            listings=[ListingOut(symbol=i.symbol, exchange=i.exchange) for i in h.listings],
            name=h.name,
            quantity=h.quantity,
            average_buy_price=h.average_buy_price,
            invested_amount=h.invested_amount,
            cost_basis_complete=h.cost_basis_complete,
        )
        for h in ledger.holdings(user_id=user_id, as_of=as_of)
    ]


def _summary_holding(v: ValuedHolding) -> SummaryHoldingOut:
    h, q = v.holding, v.quote
    return SummaryHoldingOut(
        isin=h.key.isin,
        listings=[ListingOut(symbol=i.symbol, exchange=i.exchange) for i in h.listings],
        name=h.name,
        quantity=h.quantity,
        average_buy_price=h.average_buy_price,
        invested_amount=h.invested_amount,
        cost_basis_complete=h.cost_basis_complete,
        quote_status=v.quote_status.value,
        quote=None
        if q is None
        else QuoteOut(
            symbol=q.instrument.symbol,
            exchange=q.instrument.exchange,
            price=q.price,
            currency=q.currency,
            price_timestamp=q.price_timestamp,
            retrieved_at=q.retrieved_at,
            source=q.source,
        ),
        market_value=v.market_value,
        unrealized_pnl=v.unrealized_pnl,
    )


def _freshness(s) -> FreshnessOut:
    f = freshness_of(s)
    return FreshnessOut(
        flag=f.flag, sources=list(f.sources), newest_price_at=f.newest_price_at, oldest_price_at=f.oldest_price_at,
        stale_count=f.stale_count, missing_count=f.missing_count,
        text=freshness_text(f.flag, f.holdings_count, f.stale_count, f.missing_count, list(f.sources), f.newest_price_at, f.oldest_price_at))


def _pacing(now: datetime) -> PacingOut:
    p = pace(now)
    open_at = None if p.next_open is None else p.next_open.astimezone(timezone.utc)  # every API timestamp is UTC
    return PacingOut(market_state=p.market_state.value, refresh_after_seconds=p.refresh_after_seconds, next_open=open_at,
                     text=pacing_text(p.market_state.value, p.next_open))


@router.get("/charges", response_model=ChargesOut)
def charges(
    as_of: datetime | None = None,
    user_id: UUID = Depends(get_current_user_id),
    ledger: LedgerService = Depends(get_ledger),
    config=Depends(get_charges_config),
):
    """Gross versus net-of-charges cost and realized P&L, with estimated statutory charges on trades that came without fees.
    Point-in-time: `as_of` (timezone-aware) keeps only trades at or before it."""
    if as_of is not None and (as_of.tzinfo is None or as_of.utcoffset() is None):
        raise InvalidTradeError("as_of must be timezone-aware")
    report = estimate_charges(ledger.entries(user_id=user_id), config, as_of=as_of, corporate_actions=ledger.corporate_actions)
    return present_charges(report)


@router.get("/summary", response_model=SummaryOut)
def summary(
    as_of: datetime | None = None,
    user_id: UUID = Depends(get_current_user_id),
    service: PortfolioSummaryService = Depends(get_summary_service),
):
    if as_of is not None:
        raise HistoricalValuationUnsupportedError()
    s = service.summary(user_id=user_id)
    return SummaryOut(
        valuation_time=s.valuation_time,
        valuation_status=s.valuation_status.value,
        total_trades=s.total_trades,
        holdings_count=len(s.holdings),
        valued_holdings_count=sum(1 for v in s.holdings if v.quote_status is QuoteStatus.VALUED),
        total_invested=s.total_invested,
        total_market_value=s.total_market_value,
        total_unrealized_pnl=s.total_unrealized_pnl,
        cost_basis_complete=s.cost_basis_complete,
        holdings=[_summary_holding(v) for v in s.holdings],
        freshness=_freshness(s),
        pacing=_pacing(s.valuation_time),
    )
