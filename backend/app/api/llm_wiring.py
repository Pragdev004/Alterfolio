"""Feature 019: which model answers. Order: a test-injected LLM; the in-app selection (consent and key gated); then the unchanged
environment default (`AI_PROVIDER`, offline template when none). One place, so every Copilot route behaves the same."""

import os

from fastapi import HTTPException, Request

from app.analyst.llm import TemplateLLM
from app.analyst.runtime_settings import ConsentRequired, ProviderNotConfigured
from app.analyst.service import llm_from_provider
from app.analyst.settings import ai_env
from app.api.display import render_fact


def build_llm(request: Request):
    injected = request.app.state.analyst_llm
    if injected is not None:
        return injected
    runtime = request.app.state.runtime_ai
    if runtime.selection is not None:
        try:
            env = runtime.resolved_env(ai_env())
            from app.analyst.llm_langchain import LangChainLLM  # lazy: LangChain loads only when a model is actually used
            return LangChainLLM.from_env(env)
        except ConsentRequired as exc:
            raise HTTPException(status_code=409, detail={"code": "consent_required", "message": str(exc), "provider": exc.provider}) from exc
        except (ProviderNotConfigured, ValueError) as exc:  # a message never holds a key; unknown provider or bad model is explicit, never a 500
            raise HTTPException(status_code=503, detail={"code": "ai_provider_not_configured", "message": str(exc)}) from exc
    provider = os.environ.get("AI_PROVIDER", "none")
    try:
        return TemplateLLM(render=render_fact) if provider == "none" else llm_from_provider(provider)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail={"code": "ai_provider_not_configured", "message": str(exc)}) from exc
