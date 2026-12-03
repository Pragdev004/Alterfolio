"""Feature 019: Copilot request and response models. Server-built strings only; the frontend formats nothing."""

from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class BreakdownIn(BaseModel):
    model_config = ConfigDict(extra="forbid")  # no user_id in the body: the user comes from the auth dependency only
    kind: Literal["holding", "date_range", "batch", "cashflow"]
    isin: str | None = None
    from_date: date | None = None
    to_date: date | None = None
    batch_id: UUID | None = None
    as_of: date | None = None


class CellOut(BaseModel):
    value: str | None  # the exact value (Decimal text, ISO date or text); None when unavailable
    display: str


class TotalOut(BaseModel):
    label: str
    value: str | None
    display: str


class BreakdownOut(BaseModel):
    kind: str
    title: str
    columns: list[str]
    rows: list[list[CellOut]]
    totals: list[TotalOut]
    notes: list[str]
