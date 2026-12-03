"""Feature 019: runs a Copilot question and reports exactly what a model saw. Two wrappers around the model:

- `CaptureLLM` (preview): records what the graph would send and never calls a model.
- `RecordingLLM` (ask): records the same, delegates to the real model, and for a hosted model first refuses a prompt that holds an identifier.
The graph, guards and fallbacks are unchanged: a failed draft still falls back to the raw facts.
"""

from dataclasses import dataclass

from app.analyst.egress import egress_violations
from app.analyst.harness import draft_prompt, select_passages
from app.analyst.llm import AnalystLLMError, TemplateLLM
from app.analyst.runtime_settings import BY_ID
from app.analyst.types import Draft, Fact, Passage

TOOL_ROUTES: dict[str, tuple[tuple[str, ...], bool] | None] = {
    "auto": None,
    "digital_auditor": (("bias_cost", "luck_test", "digital_auditor"), False),
    "fundamental_researcher": (("fundamental_researcher",), True),
}


class CaptureLLM:
    """Preview: remember what a model would be given, call nothing."""

    fallback_to_template = False

    def __init__(self) -> None:
        self.facts: tuple[Fact, ...] = ()
        self.passages: tuple[Passage, ...] = ()
        self.errors: tuple[str, ...] = ()

    def draft(self, question, facts, passages, errors) -> Draft:
        self.facts, self.passages, self.errors = tuple(facts), tuple(passages), tuple(errors)
        raise AnalystLLMError("preview only: no model was called")


class RecordingLLM:
    """Delegates to the real model, remembering what it was given. Attribute access falls through (plan, token_budget, ...)."""

    def __init__(self, inner, *, guard_egress: bool) -> None:
        self._inner = inner
        self._guard = guard_egress
        self.facts: tuple[Fact, ...] = ()
        self.passages: tuple[Passage, ...] = ()

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def draft(self, question, facts, passages, errors) -> Draft:
        self.facts, self.passages = tuple(facts), tuple(passages)
        if self._guard:
            bad = egress_violations(draft_prompt(question, facts, select_passages(passages), errors))
            if bad:
                raise AnalystLLMError("blocked before sending: the prompt held " + " and ".join(bad))
        return self._inner.draft(question, facts, passages, errors)


@dataclass(frozen=True)
class Provider:
    kind: str  # offline | local | hosted | environment
    provider: str
    label: str
    model: str | None
    consent_needed: bool


def describe_provider(request, inner=None) -> Provider:
    """Who would answer, from the in-app selection first, then the environment. An injected test model counts as environment."""
    runtime = request.app.state.runtime_ai
    if request.app.state.analyst_llm is None and runtime.selection is not None:
        pid, model = runtime.selection
        spec = BY_ID[pid]
        return Provider("local" if spec.local else "hosted", pid, spec.label, model, not runtime.has_consent(pid))
    if inner is None or isinstance(inner, TemplateLLM):
        return Provider("offline", "offline", "Offline template (no model)", None, False)
    return Provider("environment", "environment", "Model set in the environment", None, False)
