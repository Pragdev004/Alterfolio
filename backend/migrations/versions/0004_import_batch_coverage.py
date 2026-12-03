"""import_batches.covered_from / covered_to for Feature 016 (coverage and gaps)

Revision ID: 0004
Revises: 0003

Two nullable DATE columns: the first and last trade date (IST) among ALL valid rows of the upload, duplicates included.
Existing batches are backfilled from their stored trades' min/max; a batch with no stored rows stays NULL. The backfill reads
and writes through SQLAlchemy in Python (portable, no dialect-specific time zone SQL) and is skipped in offline `--sql` mode,
which renders DDL only. Downgrade drops both columns.
"""
import sqlalchemy as sa
from alembic import context, op

from app.db.portable_types import UTCDateTime
from app.domain.timezones import IST

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("import_batches") as batch:
        batch.add_column(sa.Column("covered_from", sa.Date(), nullable=True))
        batch.add_column(sa.Column("covered_to", sa.Date(), nullable=True))
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    trades = sa.table("trades", sa.column("import_batch_id", sa.Uuid()), sa.column("trade_timestamp", UTCDateTime()))
    batches = sa.table("import_batches", sa.column("id", sa.Uuid()), sa.column("covered_from", sa.Date()),
                       sa.column("covered_to", sa.Date()))
    spans = bind.execute(
        sa.select(trades.c.import_batch_id, sa.func.min(trades.c.trade_timestamp), sa.func.max(trades.c.trade_timestamp))
        .where(trades.c.import_batch_id.is_not(None)).group_by(trades.c.import_batch_id)
    ).all()
    for batch_id, first, last in spans:
        bind.execute(batches.update().where(batches.c.id == batch_id).values(
            covered_from=first.astimezone(IST).date(), covered_to=last.astimezone(IST).date()))


def downgrade() -> None:
    with op.batch_alter_table("import_batches") as batch:
        batch.drop_column("covered_to")
        batch.drop_column("covered_from")
