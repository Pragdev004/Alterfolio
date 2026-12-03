from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import CheckConstraint, Date, ForeignKey, ForeignKeyConstraint, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.column_types import ExactDecimal, UTCDateTime
from app.models.base import Base


class CasSnapshot(Base):
    """One imported CAS statement (Feature 020). Append-only: a newer statement is a new row. Only the masked PAN is kept."""

    __tablename__ = "cas_snapshots"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    source_label: Mapped[str] = mapped_column(String(40))
    period_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    period_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    pan_masked: Mapped[str | None] = mapped_column(String(10), nullable=True)
    warning_count: Mapped[int] = mapped_column()
    recorded_at: Mapped[datetime] = mapped_column(UTCDateTime)

    __table_args__ = (
        UniqueConstraint("user_id", "id", name="uq_cas_snapshots_user_id_id"),
        CheckConstraint("pan_masked IS NULL OR (length(pan_masked) = 10 AND substr(pan_masked, 1, 5) = 'XXXXX')", name="pan_is_masked"),
        Index("ix_cas_snapshots_user_id", "user_id"),
    )


class CasHoldingRow(Base):
    __tablename__ = "cas_holdings"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    snapshot_id: Mapped[UUID] = mapped_column()
    isin: Mapped[str] = mapped_column(String(12))
    name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(12))
    quantity: Mapped[Decimal] = mapped_column(ExactDecimal)
    price: Mapped[Decimal | None] = mapped_column(ExactDecimal, nullable=True)
    value: Mapped[Decimal] = mapped_column(ExactDecimal)
    valuation_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    __table_args__ = (
        ForeignKeyConstraint(["user_id", "snapshot_id"], ["cas_snapshots.user_id", "cas_snapshots.id"], name="fk_cas_holdings_snapshot_same_user"),
        CheckConstraint("kind IN ('EQUITY', 'MUTUAL_FUND', 'BOND')", name="kind_valid"),
        CheckConstraint("length(isin) = 12", name="isin_length"),
        CheckConstraint("CAST(quantity AS NUMERIC) >= 0 AND CAST(value AS NUMERIC) >= 0", name="non_negative"),
        Index("ix_cas_holdings_user_id", "user_id"),
    )
