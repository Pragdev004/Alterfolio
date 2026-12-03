"""Feature 018: the source registry. Profiles are grouped by a MASKED PAN only; sources are added by hand (no public API can
discover accounts); balances are typed, dated and append-only. Status is derived, never claimed. No clock of its own."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from app.domain.numeric import MAX_AMOUNT
from app.domain.pan import InvalidPanError, mask_pan
from app.domain.sources import STALE_AFTER_DAYS, SourceKind
from app.models.source import Profile, Source, SourceBalance
from app.repositories.source_repository import SourceRepository
from app.services.errors import InvalidPanLedgerError, InvalidSourceInputError, SourceNotFoundError

MAX_LABEL = 80


def _text(name: str, value: str, limit: int = MAX_LABEL) -> str:
    v = value.strip() if isinstance(value, str) else ""
    if not v or len(v) > limit or "\x00" in v:
        raise InvalidSourceInputError(f"{name} must be 1 to {limit} characters with no NUL")
    return v


@dataclass(frozen=True)
class SourceState:
    source: Source
    latest: SourceBalance | None  # the balance in force at the viewed day
    last_updated_at: datetime | None
    status: str  # CURRENT, STALE or NO_DATA

    @property
    def is_liability(self) -> bool:
        return SourceKind(self.source.kind).is_liability


class SourceService:
    def __init__(self, repo: SourceRepository, *, clock: Callable[[], datetime], id_factory: Callable[[], UUID] = uuid4) -> None:
        self._repo, self._clock, self._new_id = repo, clock, id_factory

    @classmethod
    def for_session(cls, session, *, clock, id_factory=uuid4) -> "SourceService":
        return cls(SourceRepository(session), clock=clock, id_factory=id_factory)

    # ---- writes ----------------------------------------------------------------
    def create_profile(self, *, user_id: UUID, label: str, pan: str | None) -> Profile:
        masked = None
        if pan is not None and pan.strip():
            try:
                masked = mask_pan(pan)  # the raw value goes no further than this call
            except InvalidPanError:
                raise InvalidPanLedgerError() from None  # `from None`: the chained error holds no value either
        return self._repo.add_profile(user_id=user_id, id=self._new_id(), label=_text("label", label), pan_masked=masked,
                                      created_at=self._clock())

    def create_source(self, *, user_id: UUID, profile_id: UUID, kind: SourceKind, name: str, broker_code: str | None) -> Source:
        if self._repo.get_profile(user_id=user_id, profile_id=profile_id) is None:
            raise SourceNotFoundError("profile")
        code = None if broker_code is None or not broker_code.strip() else _text("broker_code", broker_code.upper(), 20)
        if code is not None and kind is not SourceKind.BROKER:
            raise InvalidSourceInputError("only a BROKER source can carry a broker code")
        return self._repo.add_source(user_id=user_id, id=self._new_id(), profile_id=profile_id, kind=kind.value,
                                     name=_text("name", name), broker_code=code, created_at=self._clock())

    def add_balance(self, *, user_id: UUID, source_id: UUID, as_of: date, amount: Decimal) -> SourceBalance:
        if self._repo.get_source(user_id=user_id, source_id=source_id) is None:
            raise SourceNotFoundError()
        now = self._clock()
        if not isinstance(amount, Decimal) or not amount.is_finite() or amount < 0 or amount >= MAX_AMOUNT:
            raise InvalidSourceInputError("amount must be a finite number from 0 up to the calculation limit")
        if as_of > now.date() + timedelta(days=1):
            raise InvalidSourceInputError("a balance cannot be dated in the future")
        return self._repo.add_balance(user_id=user_id, id=self._new_id(), source_id=source_id, as_of=as_of, amount=amount, recorded_at=now)

    # ---- reads -----------------------------------------------------------------
    def profiles(self, *, user_id: UUID) -> list[Profile]:
        return self._repo.list_profiles(user_id=user_id)

    def balances(self, *, user_id: UUID, source_id: UUID) -> list[SourceBalance]:
        if self._repo.get_source(user_id=user_id, source_id=source_id) is None:
            raise SourceNotFoundError()
        return self._repo.list_balances(user_id=user_id, source_id=source_id)

    def states(self, *, user_id: UUID, as_of: date | None = None, last_import_at: datetime | None = None) -> list[SourceState]:
        """One state per source. A balance counts only if dated on or before `as_of` (no hindsight)."""
        now = self._clock()
        by_source: dict[UUID, list[SourceBalance]] = {}
        for b in self._repo.list_balances(user_id=user_id):
            by_source.setdefault(b.source_id, []).append(b)
        out = []
        for src in self._repo.list_sources(user_id=user_id):
            rows = by_source.get(src.id, [])
            latest = next((b for b in rows if as_of is None or b.as_of <= as_of), None)  # newest first
            if src.kind == SourceKind.BROKER.value and src.broker_code:
                updated = last_import_at
            else:
                updated = max((b.recorded_at for b in rows), default=None)
            if updated is None:
                status = "NO_DATA"
            else:
                status = "STALE" if now - updated > timedelta(days=STALE_AFTER_DAYS) else "CURRENT"
            out.append(SourceState(src, latest, updated, status))
        return out
