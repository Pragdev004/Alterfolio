"""Feature 018: GET /audit/card. Server-built facts and wording only; the frontend draws these strings to a PNG and formats nothing.
No PAN, no ISIN, no account or symbol names appear on the card."""

from pydantic import BaseModel


class CardLineOut(BaseModel):
    label: str
    value: str  # a display string, or "Unavailable"
    note: str | None = None  # why it is unavailable, or a short qualifier


class CardOut(BaseModel):
    title: str
    as_of_display: str
    archetype: str  # the behaviour archetype code, or "Unavailable"
    lines: list[CardLineOut]
    disclosures: list[str]  # confidence and data limits: always shown with the card
    footer: str
