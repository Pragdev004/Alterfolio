"""Feature 020: import a CAS statement as a dated, append-only snapshot, and read it back beside the ledger.

The statement is parsed through the `CasParser` port. The password is an argument used once: it is not stored, logged or put in
an error. Holdings are keyed by ISIN. A holding whose ISIN the ledger already holds is flagged `in_ledger` and left out of the
"not in your ledger" total, so one holding is never counted twice. Values are as printed on the statement ("as entered / CAS
snapshot"), never re-priced.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from app.domain.numeric import MAX_AMOUNT, MONEY_CONTEXT
from app.providers.cas.port import CasError, CasParser, CasStatement
from app.repositories.cas_repository import CasRepository
from app.services.errors import CasImportError

MAX_HOLDINGS = 2000
MAX_CAS_BYTES = 5 * 1024 * 1024


@dataclass(frozen=True)
class CasHoldingView:
    isin: str
    name: str
    kind: str
    quantity: Decimal
    price: Decimal | None
    value: Decimal
    valuation_date: date | None
    in_ledger: bool


@dataclass(frozen=True)
class CasSnapshotView:
    id: UUID
    source_label: str
    period_from: date | None
    period_to: date | None
    pan_masked: str | None
    recorded_at: datetime
    warning_count: int
    holdings: tuple[CasHoldingView, ...]
    not_in_ledger_value: Decimal  # sum of values of holdings the ledger does not hold
    overlap_count: int


class CasImportService:
    def __init__(self, repo: CasRepository, parser: CasParser | None, *, clock: Callable[[], datetime],
                 id_factory: Callable[[], UUID] = uuid4) -> None:
        self._repo, self._parser, self._clock, self._new_id = repo, parser, clock, id_factory

    @classmethod
    def for_session(cls, session, parser, *, clock, id_factory=uuid4) -> "CasImportService":
        return cls(CasRepository(session), parser, clock=clock, id_factory=id_factory)

    def import_statement(self, *, user_id: UUID, content: bytes, password: str) -> tuple[UUID, CasStatement]:
        if self._parser is None:
            raise CasImportError("cas_not_available", "CAS import is not available on this server")
        if not content or len(content) > MAX_CAS_BYTES:
            raise CasImportError("invalid_cas_file", f"the statement must be a PDF of at most {MAX_CAS_BYTES // (1024 * 1024)} MiB")
        if not password or len(password) > 128:
            raise CasImportError("cas_wrong_password", "enter the password that unlocks the statement")
        try:
            statement = self._parser.parse(content, password)
        except CasError as exc:
            raise CasImportError(exc.code, str(exc)) from None
        if not statement.holdings:
            raise CasImportError("cas_empty", "the statement lists no holdings that can be read")
        if len(statement.holdings) > MAX_HOLDINGS:
            raise CasImportError("invalid_cas_file", f"the statement lists more than {MAX_HOLDINGS} holdings")
        for h in statement.holdings:
            if len(h.isin) != 12 or h.quantity < 0 or h.value < 0 or h.value >= MAX_AMOUNT or h.quantity >= MAX_AMOUNT:
                raise CasImportError("cas_unreadable", "the statement holds a value outside the accepted range")
        snapshot_id = self._new_id()
        self._repo.add_snapshot(user_id=user_id, id=snapshot_id, source_label=statement.source_label, period_from=statement.period_from,
                                period_to=statement.period_to, pan_masked=statement.pan_masked, warning_count=len(statement.warnings),
                                recorded_at=self._clock())
        for h in statement.holdings:
            self._repo.add_holding(user_id=user_id, id=self._new_id(), snapshot_id=snapshot_id, isin=h.isin, name=h.name, kind=h.kind,
                                   quantity=h.quantity, price=h.price, value=h.value, valuation_date=h.valuation_date)
        return snapshot_id, statement

    def latest(self, *, user_id: UUID, ledger_isins: frozenset[str]) -> CasSnapshotView | None:
        snaps = self._repo.snapshots(user_id=user_id)
        if not snaps:
            return None
        snap = snaps[0]
        rows = self._repo.holdings(user_id=user_id, snapshot_id=snap.id)
        views = tuple(CasHoldingView(r.isin, r.name, r.kind, r.quantity, r.price, r.value, r.valuation_date, r.isin in ledger_isins) for r in rows)
        total = Decimal(0)
        for v in views:
            if not v.in_ledger:
                total = MONEY_CONTEXT.add(total, v.value)
        return CasSnapshotView(snap.id, snap.source_label, snap.period_from, snap.period_to, snap.pan_masked, snap.recorded_at,
                               snap.warning_count, views, total, sum(1 for v in views if v.in_ledger))
