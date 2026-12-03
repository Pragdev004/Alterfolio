"""Feature 019: the Copilot's read-only tools, built per request from services. They return `Fact`s only (never prose), are
point-in-time (nothing dated after the as-of day), user-scoped by the `user_id` the graph passes, and mark every unknown value
Unavailable instead of guessing. `analyst/` stays domain-only: these adapters live in the API layer, like `analyst_wiring`."""

from collections.abc import Sequence
from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID

from app.analyst.tools import QuantTool
from app.analyst.types import UNAVAILABLE, Fact
from app.domain.display import format_date
from app.domain.numeric import MONEY_CONTEXT
from app.domain.timezones import IST
from app.services.charges import estimate_charges
from app.services.charges_config import ChargesConfig
from app.services.holdings import unmatched_sell_count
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
    return tuple(notes)


def end_of_day(as_of: date) -> datetime:
    """The last instant of the as-of calendar day in IST: the same cut the rest of the analysis uses."""
    return datetime.combine(as_of, time.max, tzinfo=IST)


def digital_auditor_tool(*, ledger: LedgerService, importer: TradebookImportService, charges_config: ChargesConfig | None) -> QuantTool:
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
        return (
            f("audit.effective_trades", str(len(entries))),
            f("audit.unmatched_sells", str(unmatched)),
            f("audit.rejected_import_rows", str(rejected)),
            f("audit.coverage_gaps", str(len(gaps))),
            f("charges.estimated_total", UNAVAILABLE if total is None else str(total), "INR"),
            f("charges.share_of_turnover", UNAVAILABLE if share is None else str(share), "RATIO"),
            f("charges.trades_without_rates", str(report.trades_without_rates)),
        )

    return tool
