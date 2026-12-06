from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.domain.auth import Channel
from app.models.auth import AuthSession, OtpChallenge
from app.models.user import User

# The columns a signed-in user may change. Identity (phone, email) only ever changes by a verified sign-in.
PROFILE_FIELDS = frozenset({"display_name", "investor_label", "avatar_initials", "theme_preference", "reduced_motion", "default_landing_view"})


def _identity(channel: Channel, identifier: str) -> dict[str, str]:
    return {"phone": identifier} if channel is Channel.PHONE else {"email": identifier}


class AccountRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, user_id: UUID) -> User | None:
        return self._session.get(User, user_id)

    def by_identifier(self, channel: Channel, identifier: str) -> User | None:
        column = User.phone if channel is Channel.PHONE else User.email
        return self._session.scalars(select(User).where(column == identifier)).first()

    def create(self, user_id: UUID, channel: Channel, identifier: str, *, now: datetime, initials: str | None = None,
               display_name: str | None = None, investor_label: str | None = None) -> User:
        user = User(id=user_id, display_name=display_name, investor_label=investor_label, avatar_initials=initials,
                    last_login_at=now, **_identity(channel, identifier))
        self._session.add(user)
        self._session.flush()
        return user

    def claim_unowned(self, user_id: UUID, channel: Channel, identifier: str, *, now: datetime) -> bool:
        """Give an existing user row (the local ledger owner) its first phone or email. Only while it has neither."""
        result = self._session.execute(
            update(User).where(User.id == user_id, User.phone.is_(None), User.email.is_(None))
            .values(last_login_at=now, **_identity(channel, identifier))
        )
        self._session.flush()
        return result.rowcount == 1

    def update(self, user_id: UUID, **fields) -> User | None:
        bad = set(fields) - PROFILE_FIELDS
        if bad:
            raise ValueError(f"not a profile field: {sorted(bad)}")
        user = self.get(user_id)
        if user is None:
            return None
        for name, value in fields.items():
            setattr(user, name, value)
        self._session.flush()
        return user

    def touch_login(self, user_id: UUID, now: datetime) -> None:
        user = self.get(user_id)
        if user is not None:
            user.last_login_at = now
            self._session.flush()


class OtpRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, *, id: UUID, channel: str, identifier_hash: str, code_hash: str, created_at: datetime, expires_at: datetime) -> OtpChallenge:
        row = OtpChallenge(id=id, channel=channel, identifier_hash=identifier_hash, code_hash=code_hash, created_at=created_at,
                           expires_at=expires_at, attempts=0)
        self._session.add(row)
        self._session.flush()
        return row

    def latest_open(self, identifier_hash: str, now: datetime) -> OtpChallenge | None:
        return self._session.scalars(
            select(OtpChallenge)
            .where(OtpChallenge.identifier_hash == identifier_hash, OtpChallenge.consumed_at.is_(None), OtpChallenge.expires_at > now)
            .order_by(OtpChallenge.created_at.desc()).limit(1)
        ).first()

    def retire_open(self, identifier_hash: str, now: datetime) -> None:
        self._session.execute(
            update(OtpChallenge).where(OtpChallenge.identifier_hash == identifier_hash, OtpChallenge.consumed_at.is_(None))
            .values(consumed_at=now)
        )
        self._session.flush()

    def send_times_since(self, identifier_hash: str, since: datetime) -> list[datetime]:
        """When codes were sent to this identifier after `since`, oldest first (retired and consumed ones count)."""
        return list(self._session.scalars(
            select(OtpChallenge.created_at)
            .where(OtpChallenge.identifier_hash == identifier_hash, OtpChallenge.created_at > since)
            .order_by(OtpChallenge.created_at)
        ))

    def record_attempt(self, row: OtpChallenge) -> None:
        row.attempts += 1
        self._session.flush()

    def consume(self, row: OtpChallenge, now: datetime) -> None:
        row.consumed_at = now
        self._session.flush()

    def purge_older_than(self, cutoff: datetime) -> int:
        result = self._session.execute(delete(OtpChallenge).where(OtpChallenge.created_at < cutoff))
        self._session.flush()
        return result.rowcount


class SessionRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, *, id: UUID, user_id: UUID, token_hash: str, created_at: datetime, expires_at: datetime) -> AuthSession:
        row = AuthSession(id=id, user_id=user_id, token_hash=token_hash, created_at=created_at, expires_at=expires_at)
        self._session.add(row)
        self._session.flush()
        return row

    def active_by_hash(self, token_hash: str, now: datetime) -> AuthSession | None:
        return self._session.scalars(
            select(AuthSession).where(AuthSession.token_hash == token_hash, AuthSession.revoked_at.is_(None), AuthSession.expires_at > now)
        ).first()

    def revoke(self, token_hash: str, now: datetime) -> bool:
        row = self._session.scalars(
            select(AuthSession).where(AuthSession.token_hash == token_hash, AuthSession.revoked_at.is_(None))
        ).first()
        if row is None:
            return False
        row.revoked_at = now
        self._session.flush()
        return True
