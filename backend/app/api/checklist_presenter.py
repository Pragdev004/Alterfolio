"""Feature 021: wording for the checklist. Thresholds and statuses come from the quant module; this only labels and formats."""

from datetime import date

from app.domain.display import (CHECK_GROUPS, CHECK_LABELS, CHECKLIST_DISCLAIMER_TEXT, METRIC_LABELS, format_date, format_metric_value)
from app.quant.fundamental_audit import FLAG, PASS, UNAVAILABLE
from app.schemas.fundamentals import (ChecklistCheckOut, ChecklistCitationOut, ChecklistAuditOut, ChecklistGroupOut, ChecklistHoldingOut, ChecklistMetricOut, ChecklistSummaryOut)
from app.services.benchmarks_config import BenchmarkConfig
from app.services.fundamental_audit_service import HoldingAudit

_BASIS_TEXT = {"EXCHANGE": "filing date published by the exchange", "ASSUMED_LAG": "filing date assumed (period end plus a fixed lag), not published"}
_ORDER = ("GRAHAM", "BUFFETT", "GOVERNANCE", "POSITION")


def _check(c) -> ChecklistCheckOut:
    metrics = [ChecklistMetricOut(name=n, label=METRIC_LABELS.get(n, (n, "count"))[0], value=None if v is None else format(v, "f"),
                         display=format_metric_value(n, v)) for n, v in c.metrics if v is not None or c.status != UNAVAILABLE]
    return ChecklistCheckOut(id=c.id, label=CHECK_LABELS[c.id], status=c.status, reason=c.reason, metrics=metrics, evidence=list(c.evidence))


def _holding(ha: HoldingAudit) -> ChecklistHoldingOut:
    counts = ha.audit.counts()
    if ha.has_statements:
        text = f"{counts[PASS]} passed, {counts[FLAG]} flagged, {counts[UNAVAILABLE]} unavailable"
    else:
        text = "No verified filings ingested for this ISIN yet"
    notes = []
    if not ha.sector_known:
        notes.append("Its industry is not in the reference files, so ratios that do not suit banks may be shown for a bank.")
    if any(c.basis == "ASSUMED_LAG" for c in ha.citations):
        notes.append("Some filing dates are assumed (period end plus a fixed lag), not published by the exchange.")
    groups = [ChecklistGroupOut(id=g, label=CHECK_GROUPS[g], checks=[_check(c) for c in ha.audit.checks if c.group == g]) for g in _ORDER]
    return ChecklistHoldingOut(
        symbol=ha.symbol, isin=ha.isin, name=ha.name, has_statements=ha.has_statements,
        summary=ChecklistSummaryOut(passed=counts[PASS], flagged=counts[FLAG], unavailable=counts[UNAVAILABLE], text=text), notes=notes,
        citations=[ChecklistCitationOut(doc_id=c.doc_id, period_end_display=format_date(c.period_end), filing_date_display=format_date(c.filing_date),
                               basis=c.basis, basis_text=_BASIS_TEXT.get(c.basis, c.basis)) for c in ha.citations],
        groups=groups, copilot_question=f"Audit the fundamentals of {ha.symbol}: what do its reported statements show, and what is flagged?")


def present(audits: list[HoldingAudit], as_of: date, benchmark: BenchmarkConfig) -> ChecklistAuditOut:
    if benchmark.gsec_10y_yield is None:
        bench = "No verified 10-year G-Sec yield is configured, so the earnings-yield check is unavailable."
    else:
        bench = f"Earnings yield is compared with the configured G-Sec yield ({benchmark.source}, verified {format_date(benchmark.verified_on)})."
    return ChecklistAuditOut(
        as_of=as_of.isoformat(), as_of_display=format_date(as_of), disclaimer=CHECKLIST_DISCLAIMER_TEXT, benchmark_text=bench,
        holdings=[_holding(a) for a in audits], empty_text="" if audits else "You hold nothing on this day, so there is nothing to check.")
