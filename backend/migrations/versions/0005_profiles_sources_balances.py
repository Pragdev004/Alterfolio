"""profiles, sources and source_balances for Feature 018 (source hub)

Revision ID: 0005
Revises: 0004

PAN data is the masked form only (XXXXX1234E); a CHECK rejects anything else. source_balances is append-only by design
(no UPDATE or DELETE code path). Downgrade drops these three tables.
"""
import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

KINDS = ("BROKER", "DEMAT", "BANK", "LOAN", "CREDIT")


def upgrade() -> None:
    op.create_table(
        "profiles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("label", sa.String(80), nullable=False),
        sa.Column("pan_masked", sa.String(10), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_profiles"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_profiles_user_id_users"),
        sa.UniqueConstraint("user_id", "id", name="uq_profiles_user_id_id"),
        sa.CheckConstraint("pan_masked IS NULL OR (length(pan_masked) = 10 AND substr(pan_masked, 1, 5) = 'XXXXX')", name="pan_is_masked"),
    )
    op.create_index("ix_profiles_user_id", "profiles", ["user_id"])
    op.create_table(
        "sources",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("broker_code", sa.String(20), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_sources"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_sources_user_id_users"),
        sa.ForeignKeyConstraint(["user_id", "profile_id"], ["profiles.user_id", "profiles.id"], name="fk_sources_profile_same_user"),
        sa.UniqueConstraint("user_id", "id", name="uq_sources_user_id_id"),
        sa.CheckConstraint("kind IN (" + ", ".join(f"'{k}'" for k in KINDS) + ")", name="kind_valid"),
    )
    op.create_index("ix_sources_user_id", "sources", ["user_id"])
    op.create_table(
        "source_balances",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("as_of", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(20, 6), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_source_balances"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_source_balances_user_id_users"),
        sa.ForeignKeyConstraint(["user_id", "source_id"], ["sources.user_id", "sources.id"], name="fk_source_balances_source_same_user"),
        sa.CheckConstraint("CAST(amount AS NUMERIC) >= 0", name="amount_non_negative"),
    )
    op.create_index("ix_source_balances_user_id", "source_balances", ["user_id"])


def downgrade() -> None:
    op.drop_table("source_balances")
    op.drop_table("sources")
    op.drop_table("profiles")
