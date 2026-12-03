"""Feature 020: CAS import responses. No password and no personal detail of the statement holder is ever in a response; the PAN is
the masked form only. Money and quantities are exact strings with server-built display siblings."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel


class CasHoldingOut(BaseModel):
    isin: str
    name: str
    kind: str
    quantity: Decimal
    quantity_display: str
    price: Decimal | None
    price_display: str
    value: Decimal
    value_display: str
    in_ledger: bool
    overlap_text: str


class CasSnapshotOut(BaseModel):
    id: str
    source_label: str
    period_display: str
    pan_masked: str | None
    recorded_at: datetime
    freshness_text: str  # "As entered / CAS snapshot, imported <date>"
    warning_count: int
    holdings: list[CasHoldingOut]
    not_in_ledger_value: Decimal
    not_in_ledger_display: str
    overlap_count: int
    total_note: str


class CasLatestOut(BaseModel):
    snapshot: CasSnapshotOut | None
    empty_text: str
