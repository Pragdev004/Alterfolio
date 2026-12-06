"""Feature 033: broker connect payloads. Keys, secrets and tokens arrive as `SecretStr` and are never returned."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, SecretStr

from app.schemas.imports import RejectedRowOut


class GuideCopyOut(BaseModel):
    label: str
    value: str


class GuideStepOut(BaseModel):
    title: str
    body: str
    url: str | None
    copies: list[GuideCopyOut]  # (not `copy`: that name belongs to pydantic)


class OwnAppIn(BaseModel):
    """The user's own app at the broker. The secret is a `SecretStr`: it is never returned, logged or echoed in an error."""

    api_key: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_\-]+$")
    api_secret: SecretStr = Field(min_length=8, max_length=128)


class BrokerOut(BaseModel):
    code: str
    name: str
    auth: Literal["redirect", "paste"]
    fields: list[str]  # what step 2 asks for
    history_days: int
    limit_text: str  # exactly what this broker can fetch, in words
    setup_text: str
    setup_url: str | None
    redirect_uri: str  # the address registered once at the broker for Alterfolio's own app (redirect brokers only)
    configured: bool  # this server holds the app's key and secret; if not, the one-time setup is still to do
    connected: bool
    connected_text: str | None
    last_sync_text: str | None
    own_app_guide: list[GuideStepOut]  # empty when the server's app is the only way
    history_url: str | None  # the broker's own page for older trades; None when the API already returns enough
    history_text: str | None
    needs_reconnect: bool  # the login has ended (or, for a daily-login broker, probably has): one click starts it again
    reconnect_text: str | None


class TokenIn(BaseModel):
    access_token: SecretStr = Field(min_length=1, max_length=4096)


class AuthoriseOut(BaseModel):
    kind: Literal["redirect", "paste"]
    url: str | None


class SyncOut(BaseModel):
    import_batch_id: UUID
    imported: int
    duplicates: int
    rejected_total: int
    rejected: list[RejectedRowOut]
    ignored: int
    text: str  # the server's one-sentence summary
    notes: list[str]
