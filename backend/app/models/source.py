from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import CheckConstraint, Date, ForeignKey, ForeignKeyConstraint, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.column_types import ExactDecimal, UTCDateTime
from app.domain.sources import SourceKind
from app.models.base import Base

KINDS = tuple(k.value for k in SourceKind)


class Profile(Base):
    """A person's profile. `pan_masked` is the only PAN data kept (XXXXX1234E); the raw PAN is never stored (Feature 018)."""

    __tablename__ = "profiles"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    label: Mapped[str] = mapped_column(String(80))
    pan_masked: Mapped[str | None] = mapped_column(String(10), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)

    __table_args__ = (
        UniqueConstraint("user_id", "id", name="uq_profiles_user_id_id"),
        CheckConstraint("pan_masked IS NULL OR (length(pan_masked) = 10 AND substr(pan_masked, 1, 5) = 'XXXXX')", name="pan_is_masked"),
        Index("ix_profiles_user_id", "user_id"),
    )


class Source(Base):
    """An account the user registered by hand: no public API can discover accounts."""

    __tablename__ = "sources"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    profile_id: Mapped[UUID] = mapped_column()
    kind: Mapped[str] = mapped_column(String(16))
    name: Mapped[str] = mapped_column(String(80))
    broker_code: Mapped[str | None] = mapped_column(String(20), nullable=True)  # links a BROKER source to imported trades
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)

    __table_args__ = (
        UniqueConstraint("user_id", "id", name="uq_sources_user_id_id"),
        ForeignKeyConstraint(["user_id", "profile_id"], ["profiles.user_id", "profiles.id"], name="fk_sources_profile_same_user"),
        CheckConstraint("kind IN (" + ", ".join(f"'{k}'" for k in KINDS) + ")", name="kind_valid"),
        Index("ix_sources_user_id", "user_id"),
    )


class SourceBalance(Base):
    """Append-only typed, dated balance. A correction is a new row; nothing is updated or deleted."""

    __tablename__ = "source_balances"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    source_id: Mapped[UUID] = mapped_column()
    as_of: Mapped[date] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(ExactDecimal)
    recorded_at: Mapped[datetime] = mapped_column(UTCDateTime)

    __table_args__ = (
        ForeignKeyConstraint(["user_id", "source_id"], ["sources.user_id", "sources.id"], name="fk_source_balances_source_same_user"),
        CheckConstraint("CAST(amount AS NUMERIC) >= 0", name="amount_non_negative"),
        Index("ix_source_balances_user_id", "user_id"),
    )
