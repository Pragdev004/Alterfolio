"""Feature 019: the Copilot's read-only tools, built per request from services. They return `Fact`s only (never prose), are
point-in-time (nothing dated after the as-of day), user-scoped by the `user_id` the graph passes, and mark every unknown value
Unavailable instead of guessing. `analyst/` stays domain-only: these adapters live in the API layer, like `analyst_wiring`."""

import re
from collections.abc import Sequence
from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID

from app.analyst.tools import QuantTool
from app.analyst.types import UNAVAILABLE, Fact
from app.domain.display import CHECK_FLAG, CHECK_LABELS, CHECK_PASS, format_date
from app.domain.numeric import MONEY_CONTEXT
from app.domain.timezones import IST
from app.services.charges import estimate_charges
from app.services.charges_config import ChargesConfig
from app.quant.fundamental_audit import FLAG, PASS
from app.services.fundamental_audit_service import FundamentalAuditService, HoldingAudit
from app.services.fundamentals_store import NONE_INGESTED, FundamentalsStore
from app.services.holdings import Holding, fold_ledger, unmatched_sell_count
from app.services.import_coverage import DateRange, find_gaps, merge_ranges
from app.services.ledger import LedgerService
from app.services.tradebook_import import TradebookImportService

SOURCE = "digital_auditor"


def auditor_caveats(config: ChargesConfig | None) -> tuple[str, ...]:
    """Notes owed to the reader whenever the auditor ran. Facts are numbers only, so assumptions and confidence travel as text here."""
    notes = ["Charges are estimated from configured statutory rates for imported trades; they are not contract note figures."]
    if config is None:
        notes.append("No statutory rates are configured, so charges are not estimated.")
    elif config.verified_on is None:
        notes.append("The statutory rates are not verified against the exchanges, SEBI or your broker.")
    else:
        notes.append(f"The statutory rates were verified on {format_date(config.verified_on)}.")
    if config is not None:
        notes.append("A DP charge is included at the configured amount." if config.dp_included else
                     "DP charges are not included (no amount is configured), so the estimate is slightly low.")
    return tuple(notes)


def end_of_day(as_of: date) -> datetime:
    """The last instant of the as-of calendar day in IST: the same cut the rest of the analysis uses."""
    return datetime.combine(as_of, time.max, tzinfo=IST)


def digital_auditor_tool(*, ledger: LedgerService, importer: TradebookImportService, charges_config: ChargesConfig | None,
                         audit_service: FundamentalAuditService | None = None) -> QuantTool:
    """Ledger consistency and fee leakage, with the assumptions and confidence stated as facts beside the numbers."""

    def tool(user_id: UUID, as_of: date) -> Sequence[Fact]:
        cutoff = end_of_day(as_of)

        def f(name: str, value: str, unit: str = "COUNT") -> Fact:
            return Fact(name=name, value=value, source=SOURCE, as_of=as_of, unit=unit)

        entries = [e for e in ledger.entries(user_id=user_id) if e.trade_timestamp <= cutoff]
        unmatched = unmatched_sell_count(entries, corporate_actions=ledger.corporate_actions)

        # Uploads are cut by the dates they cover, as trades are: a file recorded later may still hold earlier trades. A rejected row
        # has no date of its own, so only files that lie entirely on or before the as-of day count (a file with no dated row counts if
        # it was recorded by then); coverage and gaps use every file and ignore dates after the as-of day.
        batches = [b.batch for b in importer.status(user_id=user_id).batches]
        seen: set[str] = set()
        rejected = 0
        for b in batches:  # newest first: only the newest upload of identical bytes counts, as in /imports/status
            inside = b.covered_to <= as_of if b.covered_to is not None else b.created_at <= cutoff
            if b.file_sha256 not in seen and inside:
                rejected += b.rejected_total
            seen.add(b.file_sha256)
        ranges = [DateRange(b.covered_from, b.covered_to) for b in batches if b.covered_from and b.covered_to]
        gaps = find_gaps(merge_ranges(ranges), as_of)

        report = estimate_charges(entries, charges_config, as_of=cutoff, corporate_actions=ledger.corporate_actions)
        turnover = Decimal(0)
        for e in entries:
            turnover = MONEY_CONTEXT.add(turnover, MONEY_CONTEXT.multiply(e.quantity, e.price_per_unit))
        total = None if report.totals is None else report.totals["total"]
        share = None if total is None or turnover == 0 else MONEY_CONTEXT.divide(total, turnover)
        facts = [
            f("audit.effective_trades", str(len(entries))),
            f("audit.unmatched_sells", str(unmatched)),
            f("audit.rejected_import_rows", str(rejected)),
            f("audit.coverage_gaps", str(len(gaps))),
            f("charges.estimated_total", UNAVAILABLE if total is None else str(total), "INR"),
            f("charges.share_of_turnover", UNAVAILABLE if share is None else str(share), "RATIO"),
            f("charges.trades_without_rates", str(report.trades_without_rates)),
        ]
        if audit_service is not None:  # portfolio-wide checklist counts over the holdings that have annual statements
            audits = audit_service.audit_holdings(user_id=user_id, as_of=as_of)
            checked = [a for a in audits if a.has_statements]
            totals = {PASS: 0, FLAG: 0, "UNAVAILABLE": 0}
            for a in checked:
                for status, n in a.audit.counts().items():
                    totals[status] += n
            facts += [f("checklist.holdings_checked", str(len(checked))), f("checklist.holdings_without_statements", str(len(audits) - len(checked))),
                      f("checklist.pass_count", str(totals[PASS])), f("checklist.flag_count", str(totals[FLAG])),
                      f("checklist.unavailable_count", str(totals["UNAVAILABLE"]))]
        return tuple(facts)

    return tool


# ---- fundamental_researcher ------------------------------------------------------------------------------------------------

MAX_HOLDINGS = 5
_WORDS = re.compile(r"[A-Za-z0-9&\-]+")
RESEARCH_SOURCE = "fundamental_researcher"
STATEMENT_SOURCE = "statements"
_PREFIX = re.compile(r"^([a-z][a-z_]{1,19}):(.+)$")


def _symbol(h: Holding) -> str:
    return h.listings[0].symbol


def pick_holdings(holdings: Sequence[Holding], *, holding_isin: str | None, question: str | None) -> list[Holding]:
    """Deterministic, never the model: the typed ISIN, else every held symbol named in the question (at most MAX_HOLDINGS)."""
    if holding_isin is not None:
        return [h for h in holdings if h.key.isin == holding_isin]
    words = {w.upper() for w in _WORDS.findall(question or "")}
    return [h for h in holdings if any(i.symbol.upper() in words for i in h.listings)][:MAX_HOLDINGS]


# headline metric per check: (metric name, display unit). Statuses and metrics are numeric facts so the numeric guard never sees a digit in a status.
AUDIT_METRICS = {
    "earnings_streak": ("loss_years", "COUNT"), "debt_to_equity": ("debt_to_equity", "MULTIPLE"), "current_ratio": ("current_ratio", "MULTIPLE"),
    "interest_coverage": ("interest_coverage", "MULTIPLE"), "earnings_yield": ("earnings_yield", "RATIO"),
    "cash_conversion": ("lowest_ratio", "RATIO"), "owner_earnings": ("owner_earnings", "INR"), "return_consistency": ("lowest_roe", "RATIO"),
    "filing_freshness": ("days_since_period_end", "DAYS"), "growth_divergence": ("receivables_growth", "RATIO"),
    "position_cross_check": ("into_deterioration", "COUNT"),
}
AUDIT_SOURCE = "fundamental_audit"
CHECKLIST_DISCLAIMER = ("The checklist items are review triggers computed from reported statements: conventions, not a verdict on the business, "
                        "a valuation or a forecast.")


def audit_facts(ha: HoldingAudit, as_of: date) -> list[Fact]:
    """One status fact per check (0 = PASS, 1 = FLAG, else Unavailable) and the headline metric when it exists."""
    facts: list[Fact] = []
    for c in ha.audit.checks:
        base = f"checklist.{ha.symbol}.{c.id}"
        source = f"statement:{c.evidence[0]}" if c.evidence else AUDIT_SOURCE
        value = CHECK_PASS if c.status == PASS else CHECK_FLAG if c.status == FLAG else UNAVAILABLE
        facts.append(Fact(name=f"{base}.status", value=value, source=source, as_of=as_of, unit="CHECK"))
        metric = AUDIT_METRICS.get(c.id)
        if metric and (m := c.metric(metric[0])) is not None:
            facts.append(Fact(name=f"{base}.{metric[0]}", value=format(m, "f"), source=source, as_of=as_of, unit=metric[1]))
    return facts


def audit_notes(ha: HoldingAudit) -> list[str]:
    """The reason behind every check that did not pass, in words, plus what the reader must know about the data."""
    notes = [f"{ha.symbol} - {CHECK_LABELS[c.id]}: {c.status}. {c.reason[0].upper() + c.reason[1:]}".rstrip(".") + "."
             for c in ha.audit.checks if c.status != PASS and c.reason]
    if not ha.sector_known:
        notes.append(f"{ha.symbol}: its industry is not in the reference files, so ratios that do not suit banks may be shown for a bank.")
    return notes


CORE_STATEMENT_LINES = ("revenue", "net_profit", "operating_cash_flow", "capex", "total_debt", "total_equity")
NOT_INGESTED_EXTRA = "Promoter pledge and auditor remarks are not ingested, so nothing is said about them."


def fundamental_researcher_tool(*, ledger: LedgerService, question: str | None, holding_isin: str | None = None,
                                fundamentals: FundamentalsStore | None = None,
                                audit_service: FundamentalAuditService | None = None) -> QuantTool:
    """Ledger context for the holding(s) in question at the as-of day (quantity, average cost, invested, cost weight, realized P&L),
    plus the latest ANNUAL statement lines public on or before that day when ingested. Prices are not part of it, so no valuation or
    prediction can come from these facts. `tool.notes(user_id, as_of)` returns the plain-text caveats owed to the reader."""

    def chosen_for(user_id: UUID, as_of: date):
        cutoff = end_of_day(as_of)
        entries = [e for e in ledger.entries(user_id=user_id) if e.trade_timestamp <= cutoff]
        summary = fold_ledger(entries, cutoff, ledger.corporate_actions, strict=False)
        return summary, cutoff, pick_holdings(summary.holdings, holding_isin=holding_isin, question=question)

    def latest_annual(isin: str | None, as_of: date):
        if fundamentals is None or not isin:
            return None
        annual = [r for r in fundamentals.records_as_of(isin, as_of) if r.period_kind == "ANNUAL"]
        return max(annual, key=lambda r: r.period_end) if annual else None

    def tool(user_id: UUID, as_of: date) -> Sequence[Fact]:
        summary, cutoff, chosen = chosen_for(user_id, as_of)
        if not chosen:
            return (Fact(name="position.selected", value=UNAVAILABLE, source=RESEARCH_SOURCE, as_of=as_of, unit="COUNT"),)
        total = Decimal(0)
        for h in summary.holdings:
            total = MONEY_CONTEXT.add(total, h.invested_amount)
        realized = {r.key: r for r in summary.realized}
        facts: list[Fact] = []
        audits = {a.isin: a for a in audit_service.audit_holdings(user_id=user_id, as_of=as_of, isins=frozenset(h.key.isin for h in chosen if h.key.isin))}             if audit_service else {}
        for h in chosen:
            p = f"position.{_symbol(h)}"

            def add(suffix: str, value: str, unit: str, _p: str = p) -> None:
                facts.append(Fact(name=f"{_p}.{suffix}", value=value, source=RESEARCH_SOURCE, as_of=as_of, unit=unit))

            add("quantity", str(h.quantity), "QTY")
            add("average_cost", str(h.average_buy_price), "INR")
            add("invested", str(h.invested_amount), "INR")
            add("cost_weight", UNAVAILABLE if total == 0 else str(MONEY_CONTEXT.divide(h.invested_amount, total)), "RATIO")
            r = realized.get(h.key)
            if r is not None:  # never sold means nothing was realized: no fact, rather than a made-up zero
                add("realized_pnl", UNAVAILABLE if r.realized_pnl is None else str(r.realized_pnl), "INR")
            if fundamentals is None:  # statements not wired: the ledger facts above are all there is
                continue
            record = latest_annual(h.key.isin, as_of)
            f = f"fundamentals.{_symbol(h)}"
            if record is None:
                facts.append(Fact(name=f"{f}.statements", value=UNAVAILABLE, source=STATEMENT_SOURCE, as_of=as_of, unit="COUNT"))
                continue
            for line in CORE_STATEMENT_LINES:
                value = record.metrics.get(line)
                facts.append(Fact(name=f"{f}.{line}", value=UNAVAILABLE if value is None else format(value, "f"),
                                  source=f"statement:{record.doc_id}", as_of=as_of, unit="INR"))
        for h in chosen:
            if h.key.isin in audits:
                facts.extend(audit_facts(audits[h.key.isin], as_of))
        return tuple(facts)

    def notes(user_id: UUID, as_of: date) -> tuple[str, ...]:
        _, _, chosen = chosen_for(user_id, as_of)
        out: list[str] = []
        if fundamentals is None:
            return ()
        for h in chosen:
            record = latest_annual(h.key.isin, as_of)
            if record is None:
                out.append(f"{_symbol(h)}: {NONE_INGESTED}.")
                continue
            how = ("published by the exchange" if record.filing_date_basis == "EXCHANGE" else
                   "an assumed date (period end plus a fixed lag), not published by the exchange")
            out.append(f"{_symbol(h)}: the latest annual statement is for the year ended {record.period_end.isoformat()}, "
                       f"treated as public from {record.filing_date.isoformat()} ({how}).")
        if audit_service:
            for ha in audit_service.audit_holdings(user_id=user_id, as_of=as_of, isins=frozenset(h.key.isin for h in chosen if h.key.isin)):
                out.extend(audit_notes(ha))
            if chosen:
                out.append(CHECKLIST_DISCLAIMER)
        if chosen:
            out.append(NOT_INGESTED_EXTRA)
        return tuple(out)

    tool.notes = notes  # type: ignore[attr-defined]
    return tool


def researcher_caveats(facts: Sequence[Fact]) -> tuple[str, ...]:
    notes = ["These are facts from your own ledger, not a view on the business: nothing here values the company or predicts its price.",
             "Cost weight is each holding's share of what you invested, not of today's market value. Latest prices are on the Holdings screen."]
    if any(f.name == "position.selected" for f in facts):
        notes.append("No holding was named or picked, so no position facts were gathered. Name a held symbol or pick a holding.")
    return tuple(notes)


def describe_passage(chunk_id: str, source_id: str, published_at: datetime) -> dict:
    """The citation fields a reader needs, derived from what retrieval already stores: `source_type` from a `<type>:<id>` source id
    (otherwise `document`), `filing_date` as the passage's own date (UTC calendar day), `doc_id` the full source id."""
    m = _PREFIX.match(source_id)
    day = published_at.astimezone(IST).date()
    return {"source_type": m.group(1) if m else "document", "filing_date": day.isoformat(), "filing_date_display": format_date(day),
            "doc_id": source_id, "chunk_id": chunk_id}


# ---- assembly shared by every route that asks a question ------------------------------------------------------------------

def assemble_tools(base_tools, *, ledger: LedgerService, importer: TradebookImportService, charges_config: ChargesConfig | None,
                   question: str, holding_isin: str | None = None, fundamentals: FundamentalsStore | None = None,
                   audit_service: FundamentalAuditService | None = None):
    """The quant tools plus the two Copilot tools, and a function giving the notes owed to the reader for the intents that ran."""
    researcher = fundamental_researcher_tool(ledger=ledger, question=question, holding_isin=holding_isin, fundamentals=fundamentals,
                                             audit_service=audit_service)
    tools = {**base_tools, "digital_auditor": digital_auditor_tool(ledger=ledger, importer=importer, charges_config=charges_config,
                                                                    audit_service=audit_service),
             "fundamental_researcher": researcher}

    def notes_for(intents, user_id: UUID, as_of: date) -> tuple[str, ...]:
        notes: tuple[str, ...] = ()
        if "digital_auditor" in intents:
            notes += auditor_caveats(charges_config)
            if audit_service is not None:
                notes += ("Checklist counts cover only holdings with ingested annual statements; the others are counted separately. " + CHECKLIST_DISCLAIMER,)
        if "fundamental_researcher" in intents:
            notes += researcher_caveats(researcher(user_id, as_of)) + researcher.notes(user_id, as_of)
        return notes

    return tools, notes_for
