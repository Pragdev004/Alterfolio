"""Feature 019: the model picker's request and response models. No response ever carries a key: `configured` and `key_source`
are facts about whether one exists, never the key."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, SecretStr


class SelectionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: str
    model: str


class KeyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: SecretStr


class ConsentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: str
    agreed: bool


class ProviderOut(BaseModel):
    id: str
    label: str
    local: bool
    configured: bool
    key_source: Literal["app", "environment"] | None
    needs_consent: bool  # hosted and not yet agreed
    consent: bool
    reachable: bool | None  # local providers only: was a server found
    models: list[str]  # local providers only: the models detected on this computer
    note: str


class SelectionOut(BaseModel):
    provider: str
    model: str


class ProvidersOut(BaseModel):
    selected: SelectionOut | None
    default_is_offline: bool  # nothing selected and no AI_PROVIDER: answers use the offline template
    providers: list[ProviderOut]
    egress_text: str
