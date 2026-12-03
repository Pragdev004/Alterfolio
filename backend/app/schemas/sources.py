"""Feature 018: source registry request and response models. The raw PAN appears only in `ProfileIn.pan` (a SecretStr, so it never
prints) and never in any response; responses carry `pan_masked` only."""

from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, SecretStr, field_validator

from app.domain.sources import SourceKind
from app.schemas.display import WithDisplay
from app.schemas.trade import MoneyOut, WhenOut


class ProfileIn(BaseModel):
    label: str
    pan: SecretStr | None = None


class SourceIn(BaseModel):
    profile_id: UUID
    kind: SourceKind
    name: str
    broker_code: str | None = None


class BalanceIn(BaseModel):
    as_of: date
    amount: Decimal

    @field_validator("amount", mode="before")
    @classmethod
    def _no_float(cls, v):
        if isinstance(v, float) or isinstance(v, bool):
            raise ValueError("send the amount as a string, e.g. \"125000.50\" (a JSON float is not exact)")
        return v


class BalanceOut(WithDisplay):
    id: UUID
    as_of: date
    as_of_display: str
    amount: MoneyOut
    recorded_at: WhenOut


class SourceOut(WithDisplay):
    id: UUID
    profile_id: UUID
    kind: SourceKind
    name: str
    broker_code: str | None
    side: Literal["ASSET", "LIABILITY"]
    status: Literal["CURRENT", "STALE", "NO_DATA"]
    status_text: str
    last_updated_at: WhenOut | None
    balance: MoneyOut | None  # the balance as you entered it, dated `balance_as_of`; None when none was entered
    balance_as_of: date | None
    basis_text: str

    def unavailable_reasons(self) -> dict[str, str]:
        return {"last_updated_at": "Nothing has been uploaded or entered for this source yet.", "balance": "No balance has been entered."}


class SourceProfileOut(BaseModel):
    id: UUID
    label: str
    pan_masked: str | None
    sources: list[SourceOut]
