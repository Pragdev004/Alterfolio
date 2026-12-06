"""Pure rules for sign-in (Feature 034): identifier shape, masking, hashing, limits. Stdlib only, no clock, no I/O.

A one-time code is stored only as an HMAC under a server secret; a session token only as its SHA-256. Neither the
code, the token, the PAN nor a CAS password ever reaches the users table.
"""
import hashlib
import hmac
import re
from datetime import timedelta
from enum import Enum
from uuid import UUID

OTP_LENGTH = 6
OTP_TTL = timedelta(minutes=10)
MAX_ATTEMPTS = 5  # wrong codes allowed per challenge
RESEND_COOLDOWN = timedelta(seconds=60)
MAX_SENDS_PER_HOUR = 5  # per identifier
SESSION_TTL = timedelta(days=30)

NAME_MAX = 40
LABEL_MAX = 60
THEMES = ("dark", "light", "system")  # the same choices as frontend/src/app/profile.ts
LANDINGS = ("/overview", "/holdings", "/sources")

_PHONE = re.compile(r"(?:\+91|91|0)?([6-9][0-9]{9})")
_EMAIL = re.compile(r"[a-z0-9._%+\-]{1,64}@(?:[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?\.)+[a-z]{2,}")
_CODE = re.compile(r"[0-9]{6}")


class Channel(str, Enum):
    PHONE = "phone"
    EMAIL = "email"


class OtpDeliveryError(Exception):
    """A code could not be delivered. The text is fixed: it never carries a provider message, a key or the code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def normalise_phone(raw: str) -> str | None:
    """An Indian mobile in any common spelling becomes +91XXXXXXXXXX; anything else is None."""
    compact = re.sub(r"[ \-()]", "", raw.strip())
    match = _PHONE.fullmatch(compact)
    return f"+91{match.group(1)}" if match else None


def normalise_email(raw: str) -> str | None:
    value = raw.strip().lower()
    if len(value) > 254 or not _EMAIL.fullmatch(value):
        return None
    return value


def mask_phone(phone: str) -> str:
    return f"+91 ******{phone[-4:]}"


def mask_email(email: str) -> str:
    return f"{email[:1]}***@{email.split('@', 1)[1]}"


def mask_identifier(channel: Channel, identifier: str) -> str:
    return mask_phone(identifier) if channel is Channel.PHONE else mask_email(identifier)


def hash_code(secret: str, challenge_id: UUID, code: str) -> str:
    return hmac.new(secret.encode(), f"otp:{challenge_id}:{code}".encode(), hashlib.sha256).hexdigest()


def hash_identifier(secret: str, identifier: str) -> str:
    """Lets the challenge table count sends per identifier without holding the phone number or address."""
    return hmac.new(secret.encode(), f"id:{identifier}".encode(), hashlib.sha256).hexdigest()


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def is_valid_code(code: str) -> bool:
    return _CODE.fullmatch(code) is not None


def clean_name(value: str | None, *, max_length: int) -> str | None:
    """Trimmed text; blank means unset. Too long or any control character is rejected, never cut."""
    if value is None:
        return None
    text = value.strip()
    if not text:
        return None
    if len(text) > max_length or not text.isprintable():
        raise ValueError("invalid text")
    return text
