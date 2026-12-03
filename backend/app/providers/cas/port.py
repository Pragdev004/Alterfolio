"""Feature 020: the CAS statement port. Stdlib and `app.domain` only; the parser library lives behind it.

A parser returns holdings and the MASKED PAN at most. It never returns the investor's name, email, mobile or address, and the
unlock password is an argument that is used once and never kept.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Protocol

KINDS = ("EQUITY", "MUTUAL_FUND", "BOND")


class CasError(Exception):
    """A statement could not be read. `code` is stable; the message is fixed text and never holds the password or file content."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(message)


@dataclass(frozen=True)
class CasHolding:
    isin: str
    name: str
    kind: str  # one of KINDS
    quantity: Decimal  # shares, units or bonds
    price: Decimal | None  # per unit, as printed
    value: Decimal  # as printed on the statement
    valuation_date: date | None


@dataclass(frozen=True)
class CasStatement:
    source_label: str  # e.g. "CAMS/KFintech" or "NSDL/CDSL demat"
    period_from: date | None
    period_to: date | None
    pan_masked: str | None
    holdings: tuple[CasHolding, ...]
    warnings: tuple[str, ...]


class CasParser(Protocol):
    def parse(self, content: bytes, password: str) -> CasStatement: ...
