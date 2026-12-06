from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import Boolean, Index, String, false
from sqlalchemy.orm import Mapped, mapped_column

from app.db.column_types import UTCDateTime
from app.models.base import Base


class User(Base):
    """An account (Feature 034). The single local user starts with no phone and no email; the first sign-in claims that row.

    Holds identity and display preferences only: never a PAN, a CAS password, a one-time code or a session token.
    """

    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime, default=lambda: datetime.now(timezone.utc)
    )
    phone: Mapped[str | None] = mapped_column(String(16), nullable=True)  # +91XXXXXXXXXX
    email: Mapped[str | None] = mapped_column(String(254), nullable=True)  # lower case
    display_name: Mapped[str | None] = mapped_column(String(40), nullable=True)
    investor_label: Mapped[str | None] = mapped_column(String(60), nullable=True)
    avatar_initials: Mapped[str | None] = mapped_column(String(2), nullable=True)
    theme_preference: Mapped[str] = mapped_column(String(8), default="dark", server_default="dark")
    reduced_motion: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    default_landing_view: Mapped[str] = mapped_column(String(16), default="/overview", server_default="/overview")
    last_login_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    __table_args__ = (
        Index("uq_users_phone", "phone", unique=True),
        Index("uq_users_email", "email", unique=True),
    )
