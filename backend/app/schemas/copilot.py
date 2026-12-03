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


class CopilotAskIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str
    as_of: date
    tool: Literal["auto", "digital_auditor", "fundamental_researcher"] = "auto"
    holding_isin: str | None = None  # the researcher's holding, chosen by you, never by the model


class FactOut(BaseModel):
    name: str
    display: str
    unit: str


class DocumentOut(BaseModel):
    chunk_id: str
    source_type: str
    filing_date: str
    filing_date_display: str
    doc_id: str


class ProviderInfoOut(BaseModel):
    kind: Literal["offline", "local", "hosted", "environment"]
    provider: str
    label: str
    model: str | None


class PreviewOut(BaseModel):
    tool: str
    intents: list[str]
    provider: ProviderInfoOut
    consent_needed: bool
    leaves_this_computer: bool  # true only for a hosted model; prompt packs always leave by your own hand
    facts: list[FactOut]
    documents: list[DocumentOut]
    prompt: str  # the exact user message a model would receive
    notes: list[str]


class EgressOut(BaseModel):
    provider: ProviderInfoOut
    leaves_this_computer: bool
    facts_sent: list[str]
    documents_sent: list[str]
    text: str


class CitationOut(BaseModel):
    kind: str
    ref: str


class CopilotAnswerOut(BaseModel):
    text: str
    citations: list[CitationOut]
    verified: bool
    as_of: str
    attempts: int
    answer_source: Literal["template", "llm"]
    provenance: dict
    tool: str
    intents: list[str]
    sources: list[DocumentOut]  # the cited passages, each with its type, date and document id
    egress: EgressOut


class PackOut(BaseModel):
    pack_id: str
    expires_in_minutes: int
    tool: str
    intents: list[str]
    facts: list[FactOut]
    documents: list[DocumentOut]
    prompt: str  # paste this into your own chat; it leaves this computer only by your hand
    instructions: list[str]


class PackVerifyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pack_id: str
    answer_text: str


class PackVerifyOut(BaseModel):
    verified: bool
    text: str  # the filled, checked answer; or, when it failed, the raw facts (never the pasted prose)
    problems: list[str]
    citations: list[CitationOut]
