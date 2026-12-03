"""Feature 021: the Business and cash quality checklist response. Every string a person reads is built on the server; the frontend
renders them as sent. No float, no raw PAN, no personal data: statements, statuses and the user's own holdings only."""

from pydantic import BaseModel


class ChecklistMetricOut(BaseModel):
    name: str
    label: str
    value: str | None  # exact Decimal text, None when unavailable
    display: str


class ChecklistCheckOut(BaseModel):
    id: str
    label: str
    status: str  # PASS, FLAG or UNAVAILABLE
    reason: str
    metrics: list[ChecklistMetricOut]
    evidence: list[str]  # doc ids of the statements used


class ChecklistGroupOut(BaseModel):
    id: str
    label: str
    checks: list[ChecklistCheckOut]


class ChecklistCitationOut(BaseModel):
    doc_id: str
    period_end_display: str
    filing_date_display: str
    basis: str
    basis_text: str


class ChecklistSummaryOut(BaseModel):
    passed: int
    flagged: int
    unavailable: int
    text: str


class ChecklistHoldingOut(BaseModel):
    symbol: str
    isin: str
    name: str | None
    has_statements: bool
    summary: ChecklistSummaryOut
    notes: list[str]
    citations: list[ChecklistCitationOut]
    groups: list[ChecklistGroupOut]
    copilot_question: str  # the question the "Audit fundamentals in Copilot" button asks


class ChecklistAuditOut(BaseModel):
    as_of: str
    as_of_display: str
    disclaimer: str
    benchmark_text: str
    holdings: list[ChecklistHoldingOut]
    empty_text: str
