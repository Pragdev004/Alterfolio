"""Runtime AI settings (Feature 019): the in-app model picker's state. Held in process memory only.

Keys are never written to disk, logged, returned, repr'd or put in an error; they are gone on restart. The selection, keys and
consents sit on top of `settings.ai_env()` (runtime wins), but a key is only ever used for ITS OWN provider: the generic
`AI_API_KEY` is ignored while a provider is selected here, so a key for one service can never be sent to another.
Stdlib only apart from `settings` (analyst stays domain-only).
"""

import os
import re
import threading
from collections.abc import Mapping
from dataclasses import dataclass

OLLAMA_URL_DEFAULT = "http://localhost:11434"
_MODEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@+-]{0,119}$")
MIN_KEY, MAX_KEY = 8, 512


class ConsentRequired(Exception):
    """A hosted provider was selected but the user has not agreed to send facts to it."""

    def __init__(self, provider: str) -> None:
        self.provider = provider
        super().__init__(f"sending facts to {provider} needs your consent")


class ProviderNotConfigured(ValueError):
    """No usable key (or no model) for the selected provider. The message never contains a key."""


@dataclass(frozen=True)
class Provider:
    id: str
    label: str
    local: bool
    key_env: str | None  # the provider's own environment variable
    chat_prefix: str  # LangChain `init_chat_model` provider id
    base_url: str | None  # OpenAI-compatible endpoint, when that is how it is reached


PROVIDERS: tuple[Provider, ...] = (
    Provider("ollama", "Ollama (on this computer)", True, None, "openai", None),  # base URL from AI_OLLAMA_URL, see ollama_url()
    Provider("groq", "Groq", False, "GROQ_API_KEY", "groq", None),
    Provider("gemini", "Google Gemini", False, "GOOGLE_API_KEY", "openai", "https://generativelanguage.googleapis.com/v1beta/openai/"),
    Provider("claude", "Anthropic Claude", False, "ANTHROPIC_API_KEY", "openai", "https://api.anthropic.com/v1/"),
    Provider("openai", "OpenAI", False, "OPENAI_API_KEY", "openai", None),
)
BY_ID = {p.id: p for p in PROVIDERS}


class Secret:
    """A key held in memory. Its repr and str never show the value."""

    __slots__ = ("_v",)

    def __init__(self, value: str) -> None:
        self._v = value

    def reveal(self) -> str:
        return self._v

    def __repr__(self) -> str:
        return "Secret(***)"

    __str__ = __repr__


def ollama_url(env: Mapping[str, str] | None = None) -> str:
    """The Ollama server to look at: AI_OLLAMA_URL, else localhost. Never taken from a request, so it cannot be pointed elsewhere."""
    source = os.environ if env is None else env
    return (source.get("AI_OLLAMA_URL") or OLLAMA_URL_DEFAULT).rstrip("/")


class RuntimeAISettings:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._selection: tuple[str, str] | None = None
        self._keys: dict[str, Secret] = {}
        self._consents: set[str] = set()

    def __repr__(self) -> str:
        return f"RuntimeAISettings(selection={self._selection!r}, keys={sorted(self._keys)!r}, consents={sorted(self._consents)!r})"

    # ---- writes ----------------------------------------------------------------------------------------------------------
    def set_selection(self, provider: str, model: str) -> None:
        if provider not in BY_ID:
            raise ValueError("unknown provider")
        if not isinstance(model, str) or not _MODEL.match(model):
            raise ValueError("model must be 1 to 120 characters: letters, digits and . _ : / @ + - only")
        with self._lock:
            self._selection = (provider, model)

    def clear_selection(self) -> None:
        with self._lock:
            self._selection = None

    def set_key(self, provider: str, key: str) -> None:
        spec = BY_ID.get(provider)
        if spec is None or spec.local:
            raise ValueError("this provider takes no key")
        key = key.strip() if isinstance(key, str) else ""
        if not (MIN_KEY <= len(key) <= MAX_KEY) or "\x00" in key or any(c.isspace() for c in key):
            raise ValueError(f"a key is {MIN_KEY} to {MAX_KEY} characters with no spaces")
        with self._lock:
            self._keys[provider] = Secret(key)

    def clear_key(self, provider: str) -> None:
        with self._lock:
            self._keys.pop(provider, None)

    def set_consent(self, provider: str, agreed: bool) -> None:
        spec = BY_ID.get(provider)
        if spec is None or spec.local:
            raise ValueError("a local provider needs no consent")
        with self._lock:
            (self._consents.add if agreed else self._consents.discard)(provider)

    # ---- reads -----------------------------------------------------------------------------------------------------------
    @property
    def selection(self) -> tuple[str, str] | None:
        return self._selection

    def has_consent(self, provider: str) -> bool:
        spec = BY_ID[provider]
        return spec.local or provider in self._consents

    def key_source(self, provider: str, env: Mapping[str, str]) -> str | None:
        """'app' (typed here), 'environment', or None. A boolean fact only: the key itself is never read out."""
        spec = BY_ID[provider]
        if spec.local:
            return None
        if provider in self._keys:
            return "app"
        return "environment" if spec.key_env and env.get(spec.key_env) else None

    def configured(self, provider: str, env: Mapping[str, str]) -> bool:
        return BY_ID[provider].local or self.key_source(provider, env) is not None

    def resolved_env(self, base_env: Mapping[str, str]) -> dict[str, str]:
        """The environment the LangChain adapter should use for the selected provider. Raises ConsentRequired or ProviderNotConfigured."""
        if self._selection is None:
            raise ProviderNotConfigured("no model is selected")
        provider, model = self._selection
        spec = BY_ID[provider]
        if not self.has_consent(provider):
            raise ConsentRequired(provider)
        env = {k: v for k, v in base_env.items() if k not in ("AI_API_KEY", "AI_BASE_URL", "AI_REASONING_EFFORT")}
        env["AI_PROVIDER"] = "langchain"
        env["AI_MODEL"] = f"{spec.chat_prefix}:{model}"
        if spec.local:
            env["AI_API_KEY"] = "ollama"  # the OpenAI client wants a value; Ollama ignores it
            env["AI_BASE_URL"] = ollama_url(base_env) + "/v1"
            return env
        secret = self._keys.get(provider)
        key = secret.reveal() if secret is not None else (base_env.get(spec.key_env) if spec.key_env else None)
        if not key:
            raise ProviderNotConfigured(f"no API key is set for {spec.label}")
        env["AI_API_KEY"] = key  # only this provider's own key: the generic AI_API_KEY is deliberately ignored
        if spec.base_url:
            env["AI_BASE_URL"] = spec.base_url
        if provider == "groq" and base_env.get("AI_REASONING_EFFORT"):
            env["AI_REASONING_EFFORT"] = base_env["AI_REASONING_EFFORT"]
        return env
