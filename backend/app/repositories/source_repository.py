from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.source import Profile, Source, SourceBalance


class SourceRepository:
    """Every method is user-scoped. Balances are append-only: there is no update or delete."""

    def __init__(self, session: Session) -> None:
        self._s = session

    def add_profile(self, *, user_id: UUID, id: UUID, label: str, pan_masked: str | None, created_at: datetime) -> Profile:
        row = Profile(id=id, user_id=user_id, label=label, pan_masked=pan_masked, created_at=created_at)
        self._s.add(row)
        self._s.flush()
        return row

    def get_profile(self, *, user_id: UUID, profile_id: UUID) -> Profile | None:
        return self._s.scalars(select(Profile).where(Profile.user_id == user_id, Profile.id == profile_id)).one_or_none()

    def list_profiles(self, *, user_id: UUID) -> list[Profile]:
        return list(self._s.scalars(select(Profile).where(Profile.user_id == user_id).order_by(Profile.created_at, Profile.id)))

    def add_source(self, *, user_id: UUID, id: UUID, profile_id: UUID, kind: str, name: str, broker_code: str | None,
                   created_at: datetime) -> Source:
        row = Source(id=id, user_id=user_id, profile_id=profile_id, kind=kind, name=name, broker_code=broker_code, created_at=created_at)
        self._s.add(row)
        self._s.flush()
        return row

    def get_source(self, *, user_id: UUID, source_id: UUID) -> Source | None:
        return self._s.scalars(select(Source).where(Source.user_id == user_id, Source.id == source_id)).one_or_none()

    def list_sources(self, *, user_id: UUID) -> list[Source]:
        return list(self._s.scalars(select(Source).where(Source.user_id == user_id).order_by(Source.created_at, Source.id)))

    def add_balance(self, *, user_id: UUID, id: UUID, source_id: UUID, as_of: date, amount: Decimal, recorded_at: datetime) -> SourceBalance:
        row = SourceBalance(id=id, user_id=user_id, source_id=source_id, as_of=as_of, amount=amount, recorded_at=recorded_at)
        self._s.add(row)
        self._s.flush()
        return row

    def list_balances(self, *, user_id: UUID, source_id: UUID | None = None) -> list[SourceBalance]:
        """Newest first by as_of, then recorded_at (the latest correction wins)."""
        q = select(SourceBalance).where(SourceBalance.user_id == user_id)
        if source_id is not None:
            q = q.where(SourceBalance.source_id == source_id)
        return list(self._s.scalars(q.order_by(SourceBalance.as_of.desc(), SourceBalance.recorded_at.desc(), SourceBalance.id)))
