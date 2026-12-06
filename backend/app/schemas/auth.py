"""Feature 034: sign-in payloads. The phone number or address is accepted on the way in and only ever returned masked."""
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictStr

from app.domain.auth import Channel


class OtpRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    channel: Channel
    identifier: str = Field(min_length=1, max_length=254)


class OtpVerifyIn(OtpRequestIn):
    code: str = Field(max_length=16)
    display_name: str | None = Field(default=None, max_length=200)  # first sign-in only; the service enforces the real limits
    investor_label: str | None = Field(default=None, max_length=200)


class ProfilePatchIn(BaseModel):
    """Only the display preferences. Identity (phone, email) never changes here, so those names are rejected, not ignored."""

    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, max_length=200)
    investor_label: str | None = Field(default=None, max_length=200)
    avatar_initials: str | None = Field(default=None, max_length=20)
    theme_preference: str | None = Field(default=None, max_length=20)
    reduced_motion: StrictBool | StrictStr | None = None  # a string reaches the service, which refuses it with a code
    default_landing_view: str | None = Field(default=None, max_length=40)


class AccountOut(BaseModel):
    id: UUID
    channel: Literal["phone", "email"] | None
    masked_identifier: str | None
    display_name: str | None
    investor_label: str | None
    avatar_initials: str | None
    theme_preference: str
    reduced_motion: bool
    default_landing_view: str
    needs_onboarding: bool


class OtpRequestedOut(BaseModel):
    channel: Channel
    masked: str
    expires_in_seconds: int
    resend_after_seconds: int
    dev_mode: bool  # True: the code was written to the server window, not sent


class SignedInOut(BaseModel):
    account: AccountOut
    is_new: bool


class MeOut(BaseModel):
    signed_in: bool
    auth_required: bool
    account: AccountOut | None
