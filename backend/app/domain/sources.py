"""Kinds of account a user may register under a profile (Feature 018). Stdlib only."""

from enum import Enum


class SourceKind(str, Enum):
    BROKER = "BROKER"
    DEMAT = "DEMAT"
    BANK = "BANK"
    LOAN = "LOAN"
    CREDIT = "CREDIT"

    @property
    def is_liability(self) -> bool:
        return self in (SourceKind.LOAN, SourceKind.CREDIT)


STALE_AFTER_DAYS = 45  # a typed balance older than this is flagged STALE; it is still shown, as entered and dated
