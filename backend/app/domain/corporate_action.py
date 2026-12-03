"""Corporate actions that change a holding's share count but not what was paid (Feature 014). Stdlib only.

Only splits and bonuses are representable: they multiply the quantity held and leave total cost unchanged, so the average
cost per share is derived, never stored. Demergers, mergers, rights issues and consolidations are NOT representable (their
cost effect cannot be derived from the ledger alone); they stay in the review register as exclusions.

`quantity_multiplier` is the factor on shares held at the start of the ex-date: a 1:1 bonus is 2, a 1:2 face-value split is 2,
a 3:2 bonus is 2.5. It must be exact and greater than 1. The effect starts at the beginning of the ex-date in IST, so a trade
dated on the ex-date is already in post-action shares.
"""

from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum

from app.domain.timezones import IST


class ActionKind(str, Enum):
    SPLIT = "split"
    BONUS = "bonus"


@dataclass(frozen=True)
class CorporateAction:
    isin: str
    ex_date: date
    kind: ActionKind
    quantity_multiplier: Decimal

    def __post_init__(self) -> None:
        if not isinstance(self.isin, str) or not self.isin.strip():
            raise ValueError("a corporate action needs an ISIN")
        if not isinstance(self.kind, ActionKind):
            raise ValueError("kind must be an ActionKind (split or bonus)")
        if not isinstance(self.quantity_multiplier, Decimal) or not self.quantity_multiplier.is_finite() \
                or self.quantity_multiplier <= 1:
            raise ValueError("quantity_multiplier must be a finite Decimal greater than 1")

    @property
    def effective_from(self) -> datetime:
        return datetime.combine(self.ex_date, time.min, tzinfo=IST)
