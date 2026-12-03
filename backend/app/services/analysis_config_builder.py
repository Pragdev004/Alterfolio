"""Feature 020: build the analysis config from the reference files, per user ledger. Replaces the empty `AnalysisConfig()` the API used.

Files are read once at start (universe, reviewed corporate-action windows, niftyindices constituent files). Per call the config is
completed from the user's own effective trades: their traded listings and first trade date set the review window, exactly as
`scripts/demo_real.py` does. No file present means no claim: an empty piece stays empty and the analyses answer Unavailable.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from uuid import UUID

from app.domain.instrument import Instrument
from app.quant.regime_split.types import RegimeParameters
from app.repositories.trade_repository import TradeRepository
from app.services.analysis_toml import UniverseFile, ReviewedWindow, load_reviewed, load_universe, resolve_corporate_actions
from app.services.portfolio_analysis import HISTORY_DAYS, AnalysisConfig
from app.services.sector_map import SectorMap, build_alternatives, candidate_for, load_sector_map, nifty50_membership


@dataclass(frozen=True)
class ReferenceBundle:
    universe: UniverseFile | None
    windows: tuple[ReviewedWindow, ...]
    sector_map: SectorMap | None


def load_reference(config_dir: Path, reference_dir: Path) -> ReferenceBundle:
    """Missing files give empty pieces. A malformed present file fails loudly (the caller decides whether that stops start-up)."""
    config_dir, reference_dir = Path(config_dir), Path(reference_dir)
    universe_file, reviewed_file = config_dir / "analysis_universe.toml", config_dir / "corporate_actions_reviewed.toml"
    return ReferenceBundle(
        universe=load_universe(universe_file) if universe_file.exists() else None,
        windows=load_reviewed(reviewed_file) if reviewed_file.exists() else (),
        sector_map=load_sector_map(reference_dir) if reference_dir.exists() else None,
    )


def build_config(bundle: ReferenceBundle, trades, *, today: date) -> AnalysisConfig:
    """`trades`: the user's effective trades (symbol, exchange, isin, trade_timestamp). `today` is passed in, never read here."""
    traded = {Instrument(t.symbol, t.exchange) for t in trades}
    universe = bundle.universe.candidates if bundle.universe else ()
    sector = bundle.sector_map
    sector_listings = {candidate_for(e).instrument for e in sector.entries.values()} if sector else set()
    listings = traded | {c.instrument for c in universe} | sector_listings
    first = min((t.trade_timestamp.date() for t in trades), default=today)
    start = first - timedelta(days=HISTORY_DAYS)
    isin_of = {Instrument(t.symbol, t.exchange): t.isin for t in trades if t.isin}
    isin_of.update({c.instrument: c.isin for c in universe})
    reviewed, known = resolve_corporate_actions(bundle.windows, listings, start, today, isin_of)
    alternatives = build_alternatives(sector, universe, reviewed, {t.isin for t in trades if t.isin})
    nifty50, nifty50_note = nifty50_membership(sector, start)
    return AnalysisConfig(
        universe=universe, universe_static=bool(bundle.universe and bundle.universe.static),
        universe_note=bundle.universe.note if bundle.universe else "",
        nifty50=nifty50, nifty50_note=nifty50_note, alternatives=alternatives,
        reference_provenance=tuple(p.to_dict() for p in (sector.provenance if sector else ())),
        corporate_action_listings=known, corporate_action_reviewed=reviewed if bundle.windows else None,
        regime_parameters=RegimeParameters())


class ConfigProvider:
    """Callable used by the API dependency: `provider(session, user_id, now) -> AnalysisConfig` (reads only the user's own trades)."""

    def __init__(self, bundle: ReferenceBundle) -> None:
        self._bundle = bundle

    def __call__(self, session, user_id: UUID, now: datetime) -> AnalysisConfig:
        return build_config(self._bundle, TradeRepository(session).list_effective(user_id=user_id), today=now.date())
