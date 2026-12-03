from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.cas import CasHoldingRow, CasSnapshot


class CasRepository:
    """Every method is user-scoped. Append-only: there is no update or delete."""

    def __init__(self, session: Session) -> None:
        self._s = session

    def add_snapshot(self, *, user_id: UUID, id: UUID, source_label: str, period_from, period_to, pan_masked: str | None,
                     warning_count: int, recorded_at: datetime) -> CasSnapshot:
        row = CasSnapshot(id=id, user_id=user_id, source_label=source_label, period_from=period_from, period_to=period_to,
                          pan_masked=pan_masked, warning_count=warning_count, recorded_at=recorded_at)
        self._s.add(row)
        self._s.flush()
        return row

    def add_holding(self, *, user_id: UUID, id: UUID, snapshot_id: UUID, isin: str, name: str, kind: str, quantity, price, value,
                    valuation_date) -> None:
        self._s.add(CasHoldingRow(id=id, user_id=user_id, snapshot_id=snapshot_id, isin=isin, name=name[:200], kind=kind, quantity=quantity,
                                  price=price, value=value, valuation_date=valuation_date))
        self._s.flush()

    def snapshots(self, *, user_id: UUID) -> list[CasSnapshot]:
        """Newest first."""
        return list(self._s.scalars(select(CasSnapshot).where(CasSnapshot.user_id == user_id)
                                    .order_by(CasSnapshot.recorded_at.desc(), CasSnapshot.id)))

    def holdings(self, *, user_id: UUID, snapshot_id: UUID) -> list[CasHoldingRow]:
        return list(self._s.scalars(select(CasHoldingRow).where(CasHoldingRow.user_id == user_id, CasHoldingRow.snapshot_id == snapshot_id)
                                    .order_by(CasHoldingRow.kind, CasHoldingRow.isin, CasHoldingRow.id)))
