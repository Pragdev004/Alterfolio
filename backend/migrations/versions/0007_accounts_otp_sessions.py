"""accounts on users, otp_challenges and auth_sessions for Feature 034 (phone and email sign-in)

Revision ID: 0007
Revises: 0006

users gains identity (phone, email, both unique and optional) and display preferences. The single local user keeps its row
and its ledger: it simply has no phone and no email until the first sign-in claims it. otp_challenges holds only hashes
(the code under an HMAC, the identifier as a keyed hash); auth_sessions holds only the SHA-256 of the cookie token.
No PAN, CAS password, code or token is ever stored on users. Downgrade drops the two tables and the new columns.
"""
import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

NEW_USER_COLUMNS = (
    "phone", "email", "display_name", "investor_label", "avatar_initials",
    "theme_preference", "reduced_motion", "default_landing_view", "last_login_at",
)


def upgrade() -> None:
    op.add_column("users", sa.Column("phone", sa.String(16), nullable=True))
    op.add_column("users", sa.Column("email", sa.String(254), nullable=True))
    op.add_column("users", sa.Column("display_name", sa.String(40), nullable=True))
    op.add_column("users", sa.Column("investor_label", sa.String(60), nullable=True))
    op.add_column("users", sa.Column("avatar_initials", sa.String(2), nullable=True))
    op.add_column("users", sa.Column("theme_preference", sa.String(8), nullable=False, server_default="dark"))
    op.add_column("users", sa.Column("reduced_motion", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("users", sa.Column("default_landing_view", sa.String(16), nullable=False, server_default="/overview"))
    op.add_column("users", sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("uq_users_phone", "users", ["phone"], unique=True)
    op.create_index("uq_users_email", "users", ["email"], unique=True)

    op.create_table(
        "otp_challenges",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("channel", sa.String(5), nullable=False),
        sa.Column("identifier_hash", sa.String(64), nullable=False),
        sa.Column("code_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_otp_challenges"),
    )
    op.create_index("ix_otp_challenges_identifier_hash", "otp_challenges", ["identifier_hash"])

    op.create_table(
        "auth_sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_auth_sessions"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_auth_sessions_user_id_users"),
    )
    op.create_index("uq_auth_sessions_token_hash", "auth_sessions", ["token_hash"], unique=True)
    op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"])


def downgrade() -> None:
    op.drop_table("auth_sessions")
    op.drop_table("otp_challenges")
    op.drop_index("uq_users_email", table_name="users")
    op.drop_index("uq_users_phone", table_name="users")
    with op.batch_alter_table("users") as batch:  # SQLite cannot drop a column in place
        for name in reversed(NEW_USER_COLUMNS):
            batch.drop_column(name)
