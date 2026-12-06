"""Feature 018: GET /overview. Every figure has a server `x_display`; a missing one says Unavailable and why."""

from typing import Literal

from pydantic import PrivateAttr

from app.schemas.display import WithDisplay
from app.schemas.trade import MoneyOut


class OverviewOut(WithDisplay):
    status: Literal["COMPLETE", "PARTIAL", "UNAVAILABLE"]
    holdings_count: int
    valued_holdings_count: int
    total_assets: MoneyOut | None
    holdings_value: MoneyOut | None
    typed_assets: MoneyOut | None  # bank, demat or cash balances as you entered them
    liabilities: MoneyOut | None  # typed only; Unavailable until entered, never 0
    net_worth: MoneyOut | None
    realized_gross: MoneyOut | None
    realized_net: MoneyOut | None  # after estimated statutory charges; see `charges_confidence_text`
    unrealized: MoneyOut | None
    credits: MoneyOut  # trading cashflow in: sell trade value, before charges
    debits: MoneyOut  # trading cashflow out: buy trade value, before charges
    net_cashflow: MoneyOut
    stale_sources: int
    freshness_text: str
    pacing_text: str
    refresh_after_seconds: int  # how long a client waits before asking again (Feature 017 pacing); the server owns the clock
    charges_confidence_text: str
    notes: list[str]
    _reasons: dict[str, str] = PrivateAttr(default_factory=dict)

    def unavailable_reasons(self) -> dict[str, str]:
        return self._reasons
