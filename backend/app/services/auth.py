"""Phone and email sign-in by one-time code (Feature 034).

Delivery is a port defined here (`OtpSender`); the adapters live in `providers/otp/` and are chosen in `api/main.py`, so this
module imports no provider. A code exists in plaintext only inside `request_otp` and the sender call: it is stored as an
HMAC, never returned, never logged here. Every failure to verify reads the same, so the answer says nothing about which
part was wrong.
"""
import hmac
import re
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol
from uuid import UUID

from sqlalchemy.orm import Session

from app.domain import auth as rules
from app.domain.auth import Channel, OtpDeliveryError
from app.models.user import User
from app.repositories.auth_repository import AccountRepository, OtpRepository, SessionRepository

INVALID_CODE_TEXT = "That code is not valid or has expired. Ask for a new one."
_INITIALS = re.compile(r"[A-Za-z0-9]{1,2}")
_HOUR = timedelta(hours=1)
_PURGE_AFTER = timedelta(days=1)


class OtpSender(Protocol):
    """Delivers a code. `dev_mode` is True for the console sender, so the screen can say where the code went."""

    dev_mode: bool

    def send(self, channel: Channel, identifier: str, code: str) -> None: ...


class AuthError(Exception):
    def __init__(self, code: str, message: str, retry_after: int | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retry_after = retry_after  # whole seconds, only for otp_rate_limited


@dataclass(frozen=True)
class Account:
    id: UUID
    phone: str | None
    email: str | None
    masked_identifier: str | None
    display_name: str | None
    investor_label: str | None
    avatar_initials: str | None  # only what the user typed; the screen derives the rest from the name
    theme_preference: str
    reduced_motion: bool
    default_landing_view: str
    needs_onboarding: bool


@dataclass(frozen=True)
class OtpRequested:
    channel: Channel
    masked: str
    expires_in_seconds: int
    resend_after_seconds: int
    dev_mode: bool


@dataclass(frozen=True)
class SignedIn:
    account: Account
    token: str  # the cookie value; only its SHA-256 is stored
    expires_at: datetime
    is_new: bool


def _seconds(delta: timedelta) -> int:
    """Whole seconds, rounded up, without going through a float."""
    return delta.days * 86400 + delta.seconds + (1 if delta.microseconds else 0)


def _random_code() -> str:
    return f"{secrets.randbelow(10 ** rules.OTP_LENGTH):0{rules.OTP_LENGTH}d}"


def _invalid_code() -> AuthError:
    return AuthError("otp_invalid", INVALID_CODE_TEXT)


def _bad_profile() -> AuthError:
    return AuthError("invalid_profile", "That profile value is not allowed.")


def _account(user: User) -> Account:
    if user.phone:
        masked = rules.mask_phone(user.phone)
    elif user.email:
        masked = rules.mask_email(user.email)
    else:
        masked = None
    return Account(
        id=user.id, phone=user.phone, email=user.email, masked_identifier=masked, display_name=user.display_name,
        investor_label=user.investor_label, avatar_initials=user.avatar_initials, theme_preference=user.theme_preference,
        reduced_motion=user.reduced_motion, default_landing_view=user.default_landing_view, needs_onboarding=user.display_name is None,
    )


def _text(value: str | None, max_length: int) -> str | None:
    try:
        return rules.clean_name(value, max_length=max_length)
    except (ValueError, AttributeError):
        raise _bad_profile() from None


class AuthService:
    def __init__(self, accounts: AccountRepository, otps: OtpRepository, sessions: SessionRepository, session: Session, *,
                 sender: OtpSender, secret: str, clock: Callable[[], datetime], id_factory: Callable[[], UUID],
                 local_user_id: UUID, code_factory: Callable[[], str] = _random_code) -> None:
        self._accounts, self._otps, self._sessions, self._session = accounts, otps, sessions, session
        self._sender, self._secret, self._clock, self._ids = sender, secret, clock, id_factory
        self._local, self._code_factory = local_user_id, code_factory

    @classmethod
    def for_session(cls, session: Session, *, sender: OtpSender, secret: str, clock: Callable[[], datetime],
                    id_factory: Callable[[], UUID], local_user_id: UUID, code_factory: Callable[[], str] = _random_code) -> "AuthService":
        return cls(AccountRepository(session), OtpRepository(session), SessionRepository(session), session, sender=sender, secret=secret,
                   clock=clock, id_factory=id_factory, local_user_id=local_user_id, code_factory=code_factory)

    # ---- asking for a code -------------------------------------------------------------------------------------------

    def request_otp(self, channel: Channel, raw_identifier: str) -> OtpRequested:
        now = self._clock()
        identifier = self._identifier(channel, raw_identifier)
        key = rules.hash_identifier(self._secret, identifier)
        times = self._otps.send_times_since(key, now - _HOUR)
        if times:
            wait = times[-1] + rules.RESEND_COOLDOWN - now
            if wait > timedelta(0):
                seconds = _seconds(wait)
                raise AuthError("otp_rate_limited", f"Wait {seconds} seconds before asking for another code.", retry_after=seconds)
        if len(times) >= rules.MAX_SENDS_PER_HOUR:
            seconds = _seconds(times[len(times) - rules.MAX_SENDS_PER_HOUR] + _HOUR - now)
            raise AuthError("otp_rate_limited", f"Too many codes were requested. Try again in {max(1, -(-seconds // 60))} minutes.", retry_after=seconds)
        code = self._code_factory()
        challenge_id = self._ids()
        try:
            with self._session.begin_nested():  # a failed delivery leaves no challenge behind and keeps the earlier code valid
                self._otps.purge_older_than(now - _PURGE_AFTER)
                self._otps.retire_open(key, now)
                self._otps.add(id=challenge_id, channel=channel.value, identifier_hash=key,
                               code_hash=rules.hash_code(self._secret, challenge_id, code), created_at=now, expires_at=now + rules.OTP_TTL)
                self._sender.send(channel, identifier, code)
        except OtpDeliveryError as exc:
            kind = "otp_channel_not_configured" if exc.code == "channel_not_configured" else "otp_delivery_failed"
            raise AuthError(kind, str(exc)) from None
        return OtpRequested(channel=channel, masked=rules.mask_identifier(channel, identifier), expires_in_seconds=_seconds(rules.OTP_TTL),
                            resend_after_seconds=_seconds(rules.RESEND_COOLDOWN), dev_mode=bool(getattr(self._sender, "dev_mode", False)))

    # ---- checking a code ---------------------------------------------------------------------------------------------

    def verify_otp(self, channel: Channel, raw_identifier: str, code: str, *, display_name: str | None = None,
                   investor_label: str | None = None) -> SignedIn:
        now = self._clock()
        identifier = self._identifier(channel, raw_identifier)
        name = _text(display_name, rules.NAME_MAX)
        label = _text(investor_label, rules.LABEL_MAX)
        challenge = self._otps.latest_open(rules.hash_identifier(self._secret, identifier), now)
        if challenge is None or challenge.attempts >= rules.MAX_ATTEMPTS or not rules.is_valid_code(code):
            raise _invalid_code()
        self._otps.record_attempt(challenge)
        if not hmac.compare_digest(rules.hash_code(self._secret, challenge.id, code), challenge.code_hash):
            if challenge.attempts >= rules.MAX_ATTEMPTS:
                self._otps.consume(challenge, now)  # five wrong codes burn it, the right one included
            raise _invalid_code()
        self._otps.consume(challenge, now)
        user, is_new = self._user_for(channel, identifier, now, name, label)
        token = secrets.token_urlsafe(32)
        expires_at = now + rules.SESSION_TTL
        self._sessions.add(id=self._ids(), user_id=user.id, token_hash=rules.hash_token(token), created_at=now, expires_at=expires_at)
        return SignedIn(account=_account(user), token=token, expires_at=expires_at, is_new=is_new)

    def _user_for(self, channel: Channel, identifier: str, now: datetime, name: str | None, label: str | None) -> tuple[User, bool]:
        user = self._accounts.by_identifier(channel, identifier)
        if user is not None:
            self._accounts.touch_login(user.id, now)
            return self._fill_blanks(user, name, label), False
        if self._accounts.claim_unowned(self._local, channel, identifier, now=now):  # the first account takes over the local ledger
            return self._fill_blanks(self._accounts.get(self._local), name, label), True
        return self._accounts.create(self._ids(), channel, identifier, now=now, display_name=name, investor_label=label), True

    def _fill_blanks(self, user: User, name: str | None, label: str | None) -> User:
        fields = {}
        if name is not None and user.display_name is None:
            fields["display_name"] = name
        if label is not None and user.investor_label is None:
            fields["investor_label"] = label
        return self._accounts.update(user.id, **fields) if fields else user

    # ---- sessions and the profile ------------------------------------------------------------------------------------

    def user_for_token(self, token: str | None) -> UUID | None:
        if not token:
            return None
        row = self._sessions.active_by_hash(rules.hash_token(token), self._clock())
        return row.user_id if row is not None else None

    def logout(self, token: str | None) -> None:
        if token:
            self._sessions.revoke(rules.hash_token(token), self._clock())

    def account(self, user_id: UUID) -> Account | None:
        user = self._accounts.get(user_id)
        return _account(user) if user is not None else None

    def update_profile(self, user_id: UUID, **fields) -> Account:
        clean: dict[str, object] = {}
        for field, value in fields.items():
            if field == "display_name":
                clean[field] = _text(value, rules.NAME_MAX)
            elif field == "investor_label":
                clean[field] = _text(value, rules.LABEL_MAX)
            elif field == "avatar_initials":
                clean[field] = self._initials(value)
            elif field == "theme_preference" and isinstance(value, str) and value in rules.THEMES:
                clean[field] = value
            elif field == "default_landing_view" and isinstance(value, str) and value in rules.LANDINGS:
                clean[field] = value
            elif field == "reduced_motion" and isinstance(value, bool):
                clean[field] = value
            else:
                raise _bad_profile()
        user = self._accounts.update(user_id, **clean)
        if user is None:
            raise AuthError("not_signed_in", "Sign in to change your profile.")
        return _account(user)

    @staticmethod
    def _initials(value: object) -> str | None:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        if isinstance(value, str) and _INITIALS.fullmatch(value.strip()):
            return value.strip().upper()
        raise _bad_profile()

    @staticmethod
    def _identifier(channel: Channel, raw: str) -> str:
        value = rules.normalise_phone(raw) if channel is Channel.PHONE else rules.normalise_email(raw)
        if value is None:
            hint = "Enter a 10-digit Indian mobile number." if channel is Channel.PHONE else "Enter a valid email address."
            raise AuthError("invalid_identifier", hint)
        return value
