"""cas_snapshots and cas_holdings for Feature 020 (CAS statement import)

Revision ID: 0006
Revises: 0005

Append-only (no UPDATE or DELETE code path). Only the masked PAN (XXXXX1234E) is stored; a CHECK rejects anything else.
The statement holder's name, email, mobile and address are never stored. Downgrade drops both tables.
"""
import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cas_snapshots",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("source_label", sa.String(40), nullable=False),
        sa.Column("period_from", sa.Date(), nullable=True),
        sa.Column("period_to", sa.Date(), nullable=True),
        sa.Column("pan_masked", sa.String(10), nullable=True),
        sa.Column("warning_count", sa.Integer(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_cas_snapshots"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_cas_snapshots_user_id_users"),
        sa.UniqueConstraint("user_id", "id", name="uq_cas_snapshots_user_id_id"),
        sa.CheckConstraint("pan_masked IS NULL OR (length(pan_masked) = 10 AND substr(pan_masked, 1, 5) = 'XXXXX')", name="pan_is_masked"),
    )
    op.create_index("ix_cas_snapshots_user_id", "cas_snapshots", ["user_id"])
    op.create_table(
        "cas_holdings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("snapshot_id", sa.Uuid(), nullable=False),
        sa.Column("isin", sa.String(12), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("kind", sa.String(12), nullable=False),
        sa.Column("quantity", sa.Numeric(20, 6), nullable=False),
        sa.Column("price", sa.Numeric(20, 6), nullable=True),
        sa.Column("value", sa.Numeric(20, 6), nullable=False),
        sa.Column("valuation_date", sa.Date(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_cas_holdings"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_cas_holdings_user_id_users"),
        sa.ForeignKeyConstraint(["user_id", "snapshot_id"], ["cas_snapshots.user_id", "cas_snapshots.id"], name="fk_cas_holdings_snapshot_same_user"),
        sa.CheckConstraint("kind IN ('EQUITY', 'MUTUAL_FUND', 'BOND')", name="kind_valid"),
        sa.CheckConstraint("length(isin) = 12", name="isin_length"),
        sa.CheckConstraint("CAST(quantity AS NUMERIC) >= 0 AND CAST(value AS NUMERIC) >= 0", name="non_negative"),
    )
    op.create_index("ix_cas_holdings_user_id", "cas_holdings", ["user_id"])


def downgrade() -> None:
    op.drop_table("cas_holdings")
    op.drop_table("cas_snapshots")
